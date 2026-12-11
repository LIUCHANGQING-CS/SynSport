"""Functional coverage for sports profiles, organizer workflows and discovery."""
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
from backend.security import COOKIE, issue_session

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
