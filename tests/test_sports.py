"""Functional coverage for sports profiles, organizer workflows and discovery."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo
import os

from fastapi.testclient import TestClient

from backend import app as application
from backend.accounts.security import COOKIE, issue_session

ORIGIN = "https://sports.test"
HEADERS = {"Origin": ORIGIN, "X-SynSport-Request": "1"}
PROFILE = {
    "display_name": "Campus player",
    "visibility": "members",
    "share_availability": False,
    "preferences": [{"sport": "badminton", "skill": "intermediate"}],
    "availability": [{"weekday": 0, "start": "18:00", "end": "19:00"}],
}


class SportsTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(application, "database", Path(folder) / "sports.sqlite3"))
        self.enterContext(patch.dict(os.environ, {"SYNSPORT_APP_ORIGIN": ORIGIN}))
        application.initialize_database()
        self.owner = self.student("owner@graduate.utm.my")
        self.member = self.student("member@graduate.utm.my")
        self.other = self.student("legacy@example.org")
        self.anonymous = self.enterContext(TestClient(application.app, base_url=ORIGIN, follow_redirects=False))
        campus = ZoneInfo("Asia/Kuala_Lumpur")
        self.start = (datetime.now(campus) + timedelta(days=2)).replace(hour=18, minute=0, second=0, microsecond=0)
        self.session = {
            "title": "Evening badminton", "sport": "badminton", "skill": "intermediate",
            "starts_at": self.start.isoformat(), "ends_at": (self.start + timedelta(hours=1)).isoformat(),
            "venue": "UTM sports hall", "location": "Court 2", "booking": "booked",
            "capacity": 4, "rules": "Bring indoor shoes.",
        }

    def student(self, email):
        with application.db() as connection:
            account = connection.execute("INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'researcher')",
                                         (email, "unused-session-fixture")).lastrowid
            connection.execute("INSERT INTO verified_emails VALUES(?,?)", (account, email))
            token = issue_session(connection, account)
        client = self.enterContext(TestClient(application.app, base_url=ORIGIN, headers=HEADERS, follow_redirects=False))
        client.cookies.set(COOKIE, token)
        return client

    def test_public_discovery_exposes_only_upcoming_published_sessions(self):
        base = "/api/sports/activities"
        draft = self.owner.post(base, json=self.session).json()
        self.assertEqual(self.anonymous.get(base + "/public").json()["activities"], [])
        self.assertEqual(self.owner.post(f"{base}/{draft['id']}/publish").status_code, 200)
        response = self.anonymous.get(base + "/public", params={
            "sport": "badminton", "location": "Court", "day": self.start.date().isoformat()})
        self.assertEqual(response.status_code, 200)
        activity = response.json()["activities"][0]
        self.assertEqual(activity["title"], self.session["title"])
        self.assertEqual(activity["places"], self.session["capacity"])
        self.assertNotIn("organizer_code", activity)
        self.assertNotIn("rules", activity)
        self.assertEqual(self.anonymous.get(base + "/public", params={"sport": "hockey"}).status_code, 422)
        self.assertEqual(self.owner.post(f"{base}/{draft['id']}/cancel", json={"confirm": True}).status_code, 200)
        self.assertEqual(self.anonymous.get(base + "/public").json()["activities"], [])

    def test_profile_validation_persistence_and_privacy(self):
        path = "/api/sports/profiles/me"
        self.assertEqual(self.anonymous.get(path).status_code, 401)
        self.assertEqual(self.other.get(path).status_code, 403)
        self.assertEqual(self.owner.get(path).json(), {"profile": None})
        self.assertEqual(self.owner.put(path, json=PROFILE, headers={"Origin": "https://foreign.test"}).status_code, 403)
        self.assertEqual(self.owner.put(path, json=PROFILE).status_code, 200)
        code = self.owner.get("/api/auth/me").json()["account_code"]
        visible = "/api/sports/profiles/" + code
        self.assertEqual(self.member.get(visible).json()["profile"]["availability"], [])
        self.assertEqual(self.member.put(visible, json=PROFILE).status_code, 405)
        self.assertEqual(self.owner.get(path).json()["profile"], PROFILE | {"contact_email": "", "contact_phone": "", "share_contact": False, "avatar_url": None})
        invalid = PROFILE | {"availability": PROFILE["availability"] + [{"weekday": 0, "start": "18:30", "end": "20:00"}]}
        self.assertEqual(self.owner.put(path, json=invalid).status_code, 422)
        self.assertEqual(self.owner.get(path).json()["profile"], PROFILE | {"contact_email": "", "contact_phone": "", "share_contact": False, "avatar_url": None})
        private = PROFILE | {"visibility": "private", "share_availability": True}
        self.assertEqual(self.owner.put(path, json=private).status_code, 200)
        self.assertEqual(self.member.get(visible).status_code, 404)
        shared = PROFILE | {"share_availability": True}
        self.assertEqual(self.owner.put(path, json=shared).status_code, 200)
        self.assertEqual(self.member.get(visible).json()["profile"]["availability"], PROFILE["availability"])

    def test_multiple_sports_editing_and_availability_access(self):
        path = "/api/sports/profiles/me"
        first = PROFILE | {
            "preferences": [
                {"sport": "badminton", "skill": "beginner"},
                {"sport": "running", "skill": "advanced"},
            ],
            "availability": [
                {"weekday": 0, "start": "07:00", "end": "08:00"},
                {"weekday": 0, "start": "18:00", "end": "19:00"},
                {"weekday": 5, "start": "09:00", "end": "11:00"},
            ],
            "share_availability": True,
        }
        saved = self.owner.put(path, json=first)
        self.assertEqual(saved.status_code, 200, saved.text)
        code = self.owner.get("/api/auth/me").json()["account_code"]
        visible = "/api/sports/profiles/" + code
        self.assertEqual(len(self.member.get(visible).json()["profile"]["availability"]), 3)
        edited = first | {
            "preferences": [{"sport": "running", "skill": "intermediate"}],
            "availability": [{"weekday": 5, "start": "10:00", "end": "12:00"}],
            "share_availability": False,
        }
        self.assertEqual(self.owner.put(path, json=edited).status_code, 200)
        self.assertEqual(self.owner.get(path).json()["profile"], edited | {"contact_email": "", "contact_phone": "", "share_contact": False, "avatar_url": None})
        public = self.member.get(visible).json()["profile"]
        self.assertEqual(public["preferences"], edited["preferences"])
        self.assertEqual(public["availability"], [])
        self.assertEqual(self.member.get(path).json(), {"profile": None})
        duplicate = edited | {"preferences": [
            {"sport": "running", "skill": "beginner"},
            {"sport": "running", "skill": "advanced"},
        ]}
        self.assertEqual(self.owner.put(path, json=duplicate).status_code, 422)
        overlap = edited | {"availability": [
            {"weekday": 5, "start": "10:00", "end": "12:00"},
            {"weekday": 5, "start": "11:00", "end": "13:00"},
        ]}
        self.assertEqual(self.owner.put(path, json=overlap).status_code, 422)
        self.assertEqual(self.owner.get(path).json()["profile"], edited | {"contact_email": "", "contact_phone": "", "share_contact": False, "avatar_url": None})
        self.assertEqual(self.anonymous.put(path, json=first, headers=HEADERS).status_code, 401)

    def test_lifecycle_authorization_capacity_and_roster(self):
        base = "/api/sports/activities"
        self.assertEqual(self.owner.post(base, json=self.session | {"capacity": 0}).status_code, 422)
        self.assertEqual(self.owner.post(base, json=self.session | {"ends_at": self.start.isoformat()}).status_code, 422)
        response = self.owner.post(base, json=self.session)
        self.assertEqual(response.status_code, 201, response.text)
        entry = response.json()
        self.assertEqual(entry["status"], "draft")
        path = f"{base}/{entry['id']}"
        self.assertEqual(self.member.get(path).status_code, 404)
        self.assertEqual(self.member.post(path + "/publish").status_code, 404)
        self.assertEqual(self.owner.post(path + "/publish").json()["status"], "published")
        self.assertEqual(self.member.get(path).json()["booking"], "booked")
        self.assertEqual(self.member.put(path, json=self.session).status_code, 404)
        self.assertEqual(self.owner.put(path, json=self.session | {"capacity": 1}).json()["places"], 1)
        with application.db() as connection:
            ids = [row[0] for row in connection.execute("SELECT id FROM accounts ORDER BY id")]
            connection.execute("INSERT INTO participants VALUES(?,?)", (entry["id"], ids[1]))
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("INSERT INTO participants VALUES(?,?)", (entry["id"], ids[0]))
        self.assertEqual(self.owner.get(path).json()["places"], 0)
        self.assertEqual(len(self.owner.get(path + "/participants").json()["participants"]), 1)
        self.assertEqual(self.member.get(path + "/participants").status_code, 404)
        self.assertEqual(self.owner.post(path + "/cancel", json={"confirm": False}).status_code, 422)
        self.assertEqual(self.member.post(path + "/cancel", json={"confirm": True}).status_code, 404)
        self.assertEqual(self.owner.post(path + "/cancel", json={"confirm": True}).json()["status"], "cancelled")
        self.assertEqual(self.owner.post(path + "/publish").status_code, 409)
        self.assertEqual(self.member.get(path).status_code, 404)

    def test_rsvp_waitlist_fifo_and_restart_persistence(self):
        base = "/api/sports/activities"
        third = self.student("third@graduate.utm.my")
        fourth = self.student("fourth@graduate.utm.my")
        created = self.owner.post(base, json=self.session | {"capacity": 1}).json()
        path = f"{base}/{created['id']}"
        self.assertEqual(self.member.post(path + "/rsvp").status_code, 404)
        self.assertEqual(self.owner.post(path + "/publish").status_code, 200)
        self.assertEqual(self.owner.post(path + "/rsvp").status_code, 409)
        self.assertEqual(self.member.post(path + "/rsvp").json()["status"], "confirmed")
        self.assertEqual(self.member.post(path + "/rsvp").json()["status"], "confirmed")
        self.assertEqual(third.post(path + "/rsvp").json(), {"status": "waitlisted", "position": 1})
        self.assertEqual(fourth.post(path + "/rsvp").json(), {"status": "waitlisted", "position": 2})
        self.assertEqual(third.get("/api/community/statistics").json()["waitlisted"], 1)
        self.assertIsNotNone(third.get("/api/sports/activities/my-participation?state=waitlisted").json()["activities"][0]["joined_at"])
        self.assertEqual(self.owner.get("/api/community/statistics").json()["organized"], 1)
        self.assertEqual(len(third.get("/api/community/calendar").json()["sessions"]), 0)
        self.assertEqual(self.owner.get(path + "/waitlist").status_code, 200)
        self.assertEqual(self.member.get(path + "/waitlist").status_code, 404)
        self.assertEqual(self.owner.get(path).json()["participant_count"], 1)
        application.initialize_database()
        self.assertEqual(third.get(path + "/rsvp").json(), {"status": "waitlisted", "position": 1})
        self.assertEqual(self.member.delete(path + "/rsvp").json()["status"], "none")
        self.assertEqual(third.get(path + "/rsvp").json()["status"], "confirmed")
        self.assertEqual(third.get("/api/community/statistics").json()["waitlisted"], 0)
        self.assertEqual(len(third.get("/api/community/calendar").json()["sessions"]), 1)
        self.assertEqual(fourth.get(path + "/rsvp").json()["position"], 1)
        self.assertEqual(third.delete(path + "/rsvp").status_code, 200)
        self.assertEqual(fourth.get(path + "/rsvp").json()["status"], "confirmed")
        self.assertEqual(len(self.owner.get(path + "/participants").json()["participants"]), 1)
        self.assertEqual(self.owner.post(path + "/cancel", json={"confirm": True}).status_code, 200)
        self.assertEqual(self.member.post(path + "/rsvp").status_code, 404)
        self.assertEqual(self.owner.get(path + "/waitlist").json()["waitlist"], [])

    def test_session_schedule_and_cancellation_notifications(self):
        created = self.owner.post("/api/sports/activities", json=self.session).json()
        path = f"/api/sports/activities/{created['id']}"
        self.owner.post(path + "/publish")
        self.member.post(path + "/rsvp")
        self.assertEqual(self.owner.put(path, json=self.session | {"venue": "New sports hall"}).status_code, 200)
        notifications = self.member.get("/api/community/notifications").json()["notifications"]
        self.assertEqual(notifications[0]["kind"], "session-update")
        self.owner.post(path + "/cancel", json={"confirm": True})
        notifications = self.member.get("/api/community/notifications").json()["notifications"]
        self.assertEqual(notifications[0]["kind"], "session-cancelled")

    def test_concurrent_last_place_goes_to_only_one_member(self):
        third = self.student("race@graduate.utm.my")
        created = self.owner.post("/api/sports/activities", json=self.session | {"capacity": 1}).json()
        path = f"/api/sports/activities/{created['id']}"
        self.owner.post(path + "/publish")
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda client: client.post(path + "/rsvp").json()["status"], (self.member, third)))
        self.assertCountEqual(results, ["confirmed", "waitlisted"])
        self.assertEqual(self.owner.get(path).json()["participant_count"], 1)
        self.assertEqual(len(self.owner.get(path + "/waitlist").json()["waitlist"]), 1)

    def test_capacity_increase_promotes_waitlist_immediately(self):
        created = self.owner.post("/api/sports/activities", json=self.session | {"capacity": 1}).json()
        path = f"/api/sports/activities/{created['id']}"
        self.owner.post(path + "/publish")
        self.member.post(path + "/rsvp")
        self.other.get(path)
        third = self.student("promote@graduate.utm.my")
        self.assertEqual(third.post(path + "/rsvp").json()["status"], "waitlisted")
        updated = self.owner.put(path, json=self.session | {"capacity": 2})
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(third.get(path + "/rsvp").json()["status"], "confirmed")
        self.assertEqual(updated.json()["participant_count"], 2)

    def test_started_session_preserves_historical_participation(self):
        created = self.owner.post("/api/sports/activities", json=self.session | {"capacity": 1}).json()
        path = f"/api/sports/activities/{created['id']}"
        self.owner.post(path + "/publish")
        self.assertEqual(self.member.post(path + "/rsvp").json()["status"], "confirmed")
        with application.db() as connection:
            connection.execute("UPDATE activities SET starts_at=?,ends_at=? WHERE id=?", (
                int((datetime.now(ZoneInfo("Asia/Kuala_Lumpur")) - timedelta(hours=2)).timestamp()),
                int((datetime.now(ZoneInfo("Asia/Kuala_Lumpur")) - timedelta(hours=1)).timestamp()), created["id"]))
        self.assertEqual(self.member.delete(path + "/rsvp").status_code, 409)
        self.assertEqual(self.member.post(path + "/rsvp").status_code, 409)
        self.assertEqual(self.owner.get(path).json()["participant_count"], 1)

    def test_attendance_correction_history_statistics_and_achievements(self):
        created = self.owner.post("/api/sports/activities", json=self.session).json()
        path = f"/api/sports/activities/{created['id']}"
        self.assertEqual(self.owner.post(path + "/publish").status_code, 200)
        self.assertEqual(self.member.post(path + "/rsvp").json()["status"], "confirmed")
        self.assertEqual(self.owner.get(path + "/attendance").status_code, 409)

        with application.db() as connection:
            connection.execute("UPDATE activities SET starts_at=unixepoch()-7200,ends_at=unixepoch()-3600 WHERE id=?", (created["id"],))
        self.assertEqual(self.member.get(path + "/attendance").status_code, 404)
        roster = self.owner.get(path + "/attendance").json()["participants"]
        self.assertEqual(roster[0]["attendance"], "pending")
        code = roster[0]["account_code"]
        endpoint = path + "/attendance/" + code
        self.assertEqual(self.member.put(endpoint, json={"status": "present"}).status_code, 404)
        self.assertEqual(self.owner.put(endpoint, json={"status": "absent"}).status_code, 200)
        self.assertEqual(self.member.get("/api/community/statistics").json()["absent"], 1)
        self.assertFalse(next(item for item in self.member.get("/api/community/achievements").json()["achievements"]
                              if item["name"] == "Played together")["earned"])
        history = self.member.get("/api/community/history").json()["sessions"]
        self.assertEqual(history[0]["attendance"], "absent")
        self.assertEqual(self.member.post(path + "/attendance/dispute", json={"note": "I attended the whole game."}).status_code, 200)
        counts = self.member.get("/api/community/statistics").json()
        self.assertEqual((counts["absent"], counts["disputed"]), (0, 1))
        self.assertEqual(self.member.post(path + "/attendance/dispute", json={"note": "Duplicate request"}).status_code, 409)
        self.assertEqual(self.owner.put(endpoint, json={"status": "present"}).status_code, 422)
        self.assertEqual(self.owner.put(endpoint, json={"status": "present", "reason": "Confirmed with the group."}).status_code, 200)
        application.initialize_database()
        counts = self.member.get("/api/community/statistics").json()
        self.assertEqual((counts["attended"], counts["absent"], counts["disputed"]), (1, 0, 0))
        self.assertTrue(next(item for item in self.member.get("/api/community/achievements").json()["achievements"]
                             if item["name"] == "Played together")["earned"])
        self.assertEqual(self.member.get("/api/community/history").json()["sessions"][0]["attendance"], "present")
        with application.db() as connection:
            events = connection.execute("SELECT action FROM attendance_events WHERE activity_id=? ORDER BY id", (created["id"],)).fetchall()
            self.assertEqual([row[0] for row in events], ["record", "dispute", "resolve"])
        self.assertEqual(self.owner.post(path + "/cancel", json={"confirm": True}).status_code, 200)
        self.assertEqual(self.member.get("/api/community/statistics").json()["attended"], 0)
        self.assertEqual(self.owner.get(path + "/attendance").status_code, 409)

    def test_dashboard_attendance_overview_permissions_and_progress(self):
        overview = "/api/sports/activities/attendance-overview"
        self.assertEqual(self.anonymous.get(overview).status_code, 401)
        self.assertEqual(self.other.get(overview).status_code, 403)
        created = self.owner.post("/api/sports/activities", json=self.session).json()
        activity_id = created["id"]
        self.owner.post(f"/api/sports/activities/{activity_id}/publish")
        self.member.post(f"/api/sports/activities/{activity_id}/rsvp")
        with application.db() as connection:
            connection.execute("UPDATE activities SET starts_at=unixepoch()-7200,ends_at=unixepoch()-3600 WHERE id=?", (activity_id,))
        owner = self.owner.get(overview).json()["sessions"][0]
        member = self.member.get(overview).json()["sessions"][0]
        self.assertEqual((owner["relation"], owner["recorded"], owner["total"]), ("organizer", 0, 1))
        self.assertEqual((member["relation"], member["attendance"]), ("participant", "pending"))
        self.assertEqual(self.owner.get(f"/api/sports/activities/{activity_id}/attendance").json()["participants"][0]["attendance"], "pending")
        code = self.member.get("/api/auth/me").json()["account_code"]
        path = f"/api/sports/activities/{activity_id}/attendance/{code}"
        self.assertEqual(self.member.put(path, json={"status": "present"}).status_code, 404)
        self.assertEqual(self.owner.put(path, json={"status": "present"}).status_code, 200)
        self.assertEqual(self.owner.put(path, json={"status": "present"}).status_code, 200)
        with application.db() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM attendance_records WHERE activity_id=?", (activity_id,)).fetchone()[0], 1)
        application.initialize_database()
        self.assertEqual(self.owner.get(overview).json()["sessions"][0]["recorded"], 1)
        self.assertEqual(self.member.get(overview).json()["sessions"][0]["attendance"], "present")
        self.assertEqual(self.member.get("/api/community/history").json()["sessions"][0]["attendance"], "present")
    def test_my_participation_separates_rsvp_and_waitlist(self):
        first = self.owner.post("/api/sports/activities", json=self.session | {"capacity": 1}).json()
        second = self.owner.post("/api/sports/activities", json=self.session | {"capacity": 1, "title": "Second game"}).json()
        for entry in (first, second):
            self.owner.post(f"/api/sports/activities/{entry['id']}/publish")
        self.member.post(f"/api/sports/activities/{first['id']}/rsvp")
        third = self.student("participation@graduate.utm.my")
        third.post(f"/api/sports/activities/{second['id']}/rsvp")
        self.member.post(f"/api/sports/activities/{second['id']}/rsvp")
        base = "/api/sports/activities/my-participation"
        confirmed = self.member.get(base, params={"state": "confirmed"})
        waiting = self.member.get(base, params={"state": "waitlisted"})
        self.assertEqual([item["id"] for item in confirmed.json()["activities"]], [first["id"]])
        self.assertEqual([item["id"] for item in waiting.json()["activities"]], [second["id"]])
        self.assertEqual(waiting.json()["activities"][0]["waitlist_position"], 1)
        self.assertEqual(self.owner.get(base).json()["activities"], [])
        self.assertEqual(self.member.get(base, params={"state": "invalid"}).status_code, 422)
        self.assertEqual(self.anonymous.get(base).status_code, 401)

    def test_discovery_participation_status_and_sort(self):
        first = self.owner.post("/api/sports/activities", json=self.session | {"capacity": 1}).json()
        second = self.owner.post("/api/sports/activities", json=self.session | {
            "title": "Later badminton", "capacity": 1,
            "starts_at": (self.start + timedelta(days=1)).isoformat(),
            "ends_at": (self.start + timedelta(days=1, hours=1)).isoformat(),
        }).json()
        for item in (first, second):
            self.owner.post(f"/api/sports/activities/{item['id']}/publish")
        self.member.post(f"/api/sports/activities/{first['id']}/rsvp")
        another = self.student("another@graduate.utm.my")
        another.post(f"/api/sports/activities/{second['id']}/rsvp")
        self.member.post(f"/api/sports/activities/{second['id']}/rsvp")
        response = self.member.get("/api/sports/activities", params={"sort": "desc"})
        self.assertEqual(response.status_code, 200)
        activities = response.json()["activities"]
        self.assertEqual([item["id"] for item in activities], [second["id"], first["id"]])
        self.assertEqual([item["participation"] for item in activities], ["waitlisted", "confirmed"])
        self.assertEqual([item["attendance"] for item in activities], [None, None])
        self.assertEqual(self.owner.get("/api/sports/activities").json()["activities"][0]["participation"], "organizer")
        self.assertEqual(self.member.get("/api/sports/activities", params={"sort": "invalid"}).status_code, 422)

    def test_match_uses_private_profile_without_exposing_it(self):
        self.assertEqual(self.member.put("/api/sports/profiles/me", json=PROFILE).status_code, 200)
        created = self.owner.post("/api/sports/activities", json=self.session).json()
        self.owner.post(f"/api/sports/activities/{created['id']}/publish")
        result = self.member.get("/api/sports/activities").json()["activities"][0]
        self.assertGreaterEqual(result["match"]["score"], 75)
        self.assertIn("Your preferred sport", result["match"]["reasons"])
        self.assertNotIn("account_id", result)

    def test_session_time_booking_and_status_persistence(self):
        base = "/api/sports/activities"
        past = (datetime.now(ZoneInfo("Asia/Kuala_Lumpur")) - timedelta(hours=2)).isoformat()
        self.assertEqual(self.owner.post(base, json=self.session | {"starts_at": past}).status_code, 422)
        created = self.owner.post(base, json=self.session)
        self.assertEqual(created.status_code, 201, created.text)
        path = f"{base}/{created.json()['id']}"
        changed = self.session | {"title": "Updated badminton", "booking": "unconfirmed", "venue": "Court B", "rules": "Bring water."}
        self.assertEqual(self.owner.put(path, json=changed).status_code, 200)
        saved = self.owner.get(path).json()
        for key in ("title", "booking", "venue", "rules"):
            self.assertEqual(saved[key], changed[key])
        self.assertEqual(self.owner.put(path, json=changed | {"starts_at": past}).status_code, 422)
        self.assertEqual(self.owner.get(path).json()["title"], changed["title"])
        self.assertEqual(self.owner.get(base, params={"mine": "true"}).json()["activities"][0]["id"], saved["id"])
        self.assertEqual(self.owner.post(path + "/publish").json()["status"], "published")
        self.assertEqual(self.owner.post(path + "/cancel", json={"confirm": True}).json()["status"], "cancelled")
        self.assertEqual(self.owner.post(path + "/cancel", json={"confirm": True}).status_code, 409)
        self.assertEqual(self.owner.put(path, json=changed).status_code, 409)

    def test_discovery_time_of_day_and_direct_details(self):
        base = "/api/sports/activities"
        morning = self.session | {
            "title": "Morning game",
            "starts_at": self.start.replace(hour=9).isoformat(),
            "ends_at": self.start.replace(hour=10).isoformat(),
        }
        for payload in (morning, self.session):
            created = self.owner.post(base, json=payload).json()
            self.assertEqual(self.owner.post(f"{base}/{created['id']}/publish").status_code, 200)
        result = self.member.get(base, params={
            "day": self.start.date().isoformat(), "time_from": "17:00", "time_until": "19:00",
            "sport": "badminton", "skill": "intermediate",
        })
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual([item["title"] for item in result.json()["activities"]], ["Evening badminton"])
        self.assertEqual(result.json()["activities"][0]["places"], self.session["capacity"])
        self.assertEqual(self.member.get(base, params={"time_from": "19:00", "time_until": "17:00"}).status_code, 422)
        self.assertEqual(self.member.get(base, params={"time_from": "invalid"}).status_code, 422)
        self.assertEqual(self.member.get(base, params={"time_from": "21:00"}).json()["activities"], [])

    def test_discovery_combines_filters_and_profile_preferences(self):
        base = "/api/sports/activities"
        self.assertEqual(self.member.put("/api/sports/profiles/me", json=PROFILE).status_code, 200)
        for sport in ("badminton", "football"):
            session = self.owner.post(base, json=self.session | {"sport": sport, "title": "Evening " + sport}).json()
            self.assertEqual(self.owner.post(f"{base}/{session['id']}/publish").status_code, 200)
        self.assertEqual(self.owner.post(base, json=self.session).status_code, 201)
        filters = {"q": "Court 2", "day": self.start.date().isoformat(), "sport": "badminton",
                   "skill": "intermediate", "preferred": "true",
                   "after": (self.start - timedelta(minutes=10)).isoformat(),
                   "before": (self.start + timedelta(minutes=10)).isoformat()}
        response = self.member.get(base, params=filters)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual([entry["title"] for entry in response.json()["activities"]], ["Evening badminton"])
        self.assertEqual(self.member.get(base, params=filters | {"sport": "football"}).json()["activities"], [])
        self.assertEqual(len(self.member.get(base).json()["activities"]), 2)
        page = self.member.get(base, params={"limit": 1}).json()
        self.assertTrue(page["has_more"])
        self.assertNotEqual(self.member.get(base, params={"limit": 1, "offset": 1}).json()["activities"][0]["id"],
                            page["activities"][0]["id"])
        for invalid in ({"skill": "expert"}, {"sport": "hockey"}, {"day": "bad-date"}, {"after": "2030-01-01T09:00"},
                        {"after": filters["before"], "before": filters["after"]}):
            self.assertEqual(self.member.get(base, params=invalid).status_code, 422)
