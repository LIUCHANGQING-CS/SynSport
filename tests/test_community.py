"""Community routes use actual accounts, ownership, and profile visibility."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import app as application
from backend.accounts.security import COOKIE, issue_session

ORIGIN = "https://sports.test"
HEADERS = {"Origin": ORIGIN, "X-SynSport-Request": "1"}


class CommunityTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(application, "database", Path(folder) / "community.sqlite3"))
        self.enterContext(patch.dict(os.environ, {"SYNSPORT_APP_ORIGIN": ORIGIN}))
        application.initialize_database()
        self.alex = self.member("alex@graduate.utm.my")
        self.sam = self.member("sam@graduate.utm.my")
        self.alex.put("/api/sports/profiles/me", json={"display_name": "Alex", "visibility": "members", "share_availability": False, "preferences": [{"sport": "badminton", "skill": "beginner"}], "availability": []})
        self.sam.put("/api/sports/profiles/me", json={"display_name": "Sam", "visibility": "members", "share_availability": False, "preferences": [], "availability": []})

    def member(self, email):
        with application.db() as connection:
            account = connection.execute("INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'researcher')", (email, "fixture")).lastrowid
            connection.execute("INSERT INTO verified_emails VALUES(?,?)", (account, email))
            token = issue_session(connection, account)
        client = self.enterContext(TestClient(application.app, base_url=ORIGIN, headers=HEADERS))
        client.cookies.set(COOKIE, token)
        return client

    def test_partner_privacy_and_direct_messages(self):
        base = "/api/community"
        code = self.sam.get("/api/auth/me").json()["account_code"]
        self.assertEqual(len(self.alex.get(base + "/partners").json()["people"]), 1)
        self.assertEqual(self.alex.get(base + "/connections").status_code, 404)
        self.assertEqual(self.alex.post(base + "/connections", json={"account_code": code}).status_code, 405)
        self.assertEqual(self.sam.put(base + "/settings", json={"discoverable": False, "allow_messages": True}).status_code, 200)
        self.assertEqual(self.alex.post(base + "/messages/" + code, json={"body": "Hello"}).status_code, 404)
        self.assertEqual(self.sam.put(base + "/settings", json={"discoverable": True, "allow_messages": True}).status_code, 200)
        self.assertEqual(self.alex.post(base + "/messages/" + code, json={"body": "Hello"}).status_code, 201)
        self.assertEqual(self.sam.get(base + "/messages").json()["conversations"][0]["unread"], 1)
        self.sam.get(base + "/messages/" + self.alex.get("/api/auth/me").json()["account_code"])
        self.assertEqual(self.sam.get(base + "/messages").json()["conversations"][0]["unread"], 0)
        self.assertEqual(self.sam.get(base + "/notifications").json()["notifications"][0]["kind"], "message")
        self.assertIsNotNone(self.sam.get(base + "/notifications").json()["notifications"][0]["read_at"])
        self.assertEqual(self.sam.put(base + "/settings", json={"discoverable": False, "allow_messages": False}).status_code, 200)
        hidden = self.alex.get(base + "/partners").json()["people"]
        self.assertEqual(len(hidden), 1)
        self.assertEqual(hidden[0]["profile"]["display_name"], "Private member")
        self.assertEqual(hidden[0]["profile"]["preferences"], [])
        self.assertFalse(hidden[0]["can_message"])
        self.assertEqual(self.alex.get(base + "/partners?sport=badminton").json()["people"], [])
        self.assertEqual(self.alex.post(base + "/messages/" + code, json={"body": "Again"}).status_code, 403)
        self.assertEqual(len(self.alex.get(base + "/messages/" + code).json()["messages"]), 1)
        with application.db() as connection:
            self.assertFalse(connection.execute("SELECT 1 FROM sqlite_schema WHERE name='connections'").fetchone())

    def test_direct_message_idempotency_and_history_cursor(self):
        code = self.sam.get("/api/auth/me").json()["account_code"]
        path = "/api/community/messages/" + code
        payload = {"body": "Hello", "client_nonce": "test-message-nonce-0001"}
        first = self.alex.post(path, json=payload)
        again = self.alex.post(path, json=payload)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.json(), again.json())
        self.assertEqual(len(self.sam.get("/api/community/messages").json()["conversations"]), 1)
        self.assertEqual(self.alex.post(path, json=payload | {"body": "Changed"}).status_code, 409)
        for index in range(30):
            self.assertEqual(self.alex.post(path, json={"body": f"Message {index}"}).status_code, 201 if index < 29 else 429)
        with application.db() as connection:
            sender = connection.execute("SELECT id FROM accounts WHERE username=?", ("alex@graduate.utm.my",)).fetchone()[0]
            recipient = connection.execute("SELECT id FROM accounts WHERE username=?", ("sam@graduate.utm.my",)).fetchone()[0]
            connection.executemany("INSERT INTO messages(sender,recipient,body,created) VALUES(?,?,?,datetime('now','-2 days'))",
                                   [(sender, recipient, f"Old {index}") for index in range(40)])
        latest = self.sam.get("/api/community/messages/" + self.alex.get("/api/auth/me").json()["account_code"]).json()
        self.assertEqual(len(latest["messages"]), 50)
        self.assertTrue(latest["has_more"])
        older = self.sam.get("/api/community/messages/" + self.alex.get("/api/auth/me").json()["account_code"],
                             params={"before_id": latest["messages"][0]["id"]}).json()
        self.assertEqual(len(older["messages"]), 20)
        self.assertFalse(older["has_more"])

    def test_partner_filters_use_shared_availability_and_real_preferences(self):
        base = "/api/community/partners"
        self.alex.put("/api/sports/profiles/me", json={"display_name": "Alex", "visibility": "members", "share_availability": False,
            "preferences": [{"sport": "badminton", "skill": "beginner"}],
            "availability": [{"weekday": 0, "start": "18:00", "end": "20:00"}]})
        self.sam.put("/api/sports/profiles/me", json={"display_name": "Sam", "visibility": "members", "share_availability": True,
            "preferences": [{"sport": "badminton", "skill": "intermediate"}],
            "availability": [{"weekday": 0, "start": "19:00", "end": "21:00"}]})
        self.assertEqual(len(self.alex.get(base + "?sport=badminton&skill=intermediate&q=sAm").json()["people"]), 1)
        self.assertEqual(self.alex.get(base + "?sport=badminton&skill=beginner").json()["people"], [])
        person = self.alex.get(base + "?weekday=0&period=evening&available_only=true").json()["people"][0]
        self.assertTrue(person["availability_overlap"])
        self.assertIsNone(person["match"])
        self.assertEqual(self.alex.get(base + "?weekday=1").json()["people"], [])
        self.sam.put("/api/sports/profiles/me", json={"display_name": "Sam", "visibility": "members", "share_availability": False,
            "preferences": [], "availability": [{"weekday": 0, "start": "19:00", "end": "21:00"}]})
        self.assertEqual(self.alex.get(base + "?available_only=true").json()["people"], [])

    def test_registered_member_without_profile_is_listed_privately(self):
        newcomer = self.member("new@graduate.utm.my")
        code = newcomer.get("/api/auth/me").json()["account_code"]
        result = self.alex.get("/api/community/partners").json()["people"]
        person = next(item for item in result if item["account_code"] == code)
        self.assertEqual(person["profile"]["display_name"], "Private member")
        self.assertFalse(person["can_message"])

    def test_facilities_are_derived_from_upcoming_sessions(self):
        payload = {"title": "Evening badminton", "sport": "badminton", "skill": "all",
                   "starts_at": "2030-01-07T18:00:00+08:00", "ends_at": "2030-01-07T19:00:00+08:00",
                   "venue": "UTM Sports Hall", "location": "Court 2", "booking": "pending",
                   "capacity": 8, "rules": "Indoor shoes"}
        created = self.alex.post("/api/sports/activities", json=payload)
        self.assertEqual(created.status_code, 201, created.text)
        activity = created.json()
        activity_id = activity.get("id") or activity.get("activity", {}).get("id")
        published = self.alex.post(f"/api/sports/activities/{activity_id}/publish")
        self.assertIn(published.status_code, (200, 201), published.text)
        result = self.sam.get("/api/community/facilities?q=sports%20hall&sport=badminton&day=2030-01-07")
        self.assertEqual(result.status_code, 200, result.text)
        facility = result.json()["facilities"][0]
        self.assertEqual(facility["venue"], "UTM Sports Hall")
        self.assertEqual(facility["sports"], ["badminton"])
        self.assertEqual(facility["sessions"][0]["booking"], "pending")
        self.assertEqual(self.sam.get("/api/community/facilities?day=2030-01-08").json()["facilities"], [])

    def test_club_and_tournament_ownership(self):
        base = "/api/community"
        club = self.alex.post(base + "/clubs", json={"name": "Badminton club", "sport": "badminton", "description": "Weekly games"})
        self.assertEqual(club.status_code, 201, club.text)
        club_id = club.json()["id"]
        self.assertEqual(self.sam.post(base + "/clubs", json={"name": "BADMINTON CLUB", "sport": "badminton", "description": "Duplicate"}).status_code, 409)
        details = self.sam.get(base + f"/clubs/{club_id}").json()
        self.assertEqual(details["members"], 1)
        self.assertEqual(details["member_codes"], [self.alex.get("/api/auth/me").json()["account_code"]])
        self.assertFalse(details["joined"])
        self.assertEqual(self.sam.post(base + f"/clubs/{club_id}/join").status_code, 200)
        self.assertTrue(self.sam.get(base + f"/clubs/{club_id}").json()["joined"])
        self.assertEqual(self.sam.get(base + f"/clubs/{club_id}").json()["members"], 2)
        self.assertEqual(self.sam.delete(base + f"/clubs/{club_id}/join").status_code, 200)
        self.assertEqual(self.sam.get(base + f"/clubs/{club_id}").json()["members"], 1)
        self.assertTrue(self.alex.get(base + "/clubs").json()["clubs"][0]["owned"])
        self.assertEqual(self.sam.put(base + f"/clubs/{club_id}", json={"name": "Changed", "sport": "running"}).status_code, 404)
        self.assertEqual(self.alex.put(base + f"/clubs/{club_id}", json={"name": "Running club", "sport": "running", "description": "Morning runs"}).status_code, 200)
        self.assertEqual(self.alex.get(base + "/clubs").json()["clubs"][0]["name"], "Running club")
        self.assertEqual(self.sam.delete(base + f"/clubs/{club_id}").status_code, 404)
        self.assertEqual(self.alex.delete(base + f"/clubs/{club_id}").status_code, 200)
        self.assertEqual(self.sam.get(base + "/clubs").json()["clubs"], [])
        payload = {"title": "Campus open", "sport": "badminton", "venue": "Court 1", "starts_at": "2030-01-01T10:00:00+08:00", "capacity": 2, "description": "Bring a racket"}
        event = self.alex.post(base + "/tournaments", json=payload)
        self.assertEqual(event.status_code, 201, event.text)
        event_id = event.json()["id"]
        self.assertEqual(self.sam.post(base + f"/tournaments/{event_id}/cancel").status_code, 404)
        self.assertEqual(self.sam.post(base + f"/tournaments/{event_id}/join").status_code, 200)
        self.assertEqual(self.alex.post(base + f"/tournaments/{event_id}/cancel").status_code, 200)
        self.assertEqual(self.sam.post(base + f"/tournaments/{event_id}/join").status_code, 404)


if __name__ == "__main__":
    unittest.main()
