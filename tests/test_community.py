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
        self.assertEqual(self.sam.put(base + "/settings", json={"discoverable": False, "allow_messages": False}).status_code, 200)
        self.assertEqual(self.alex.get(base + "/partners").json()["people"], [])
        self.assertEqual(self.alex.post(base + "/messages/" + code, json={"body": "Again"}).status_code, 403)
        self.assertEqual(len(self.alex.get(base + "/messages/" + code).json()["messages"]), 1)
        with application.db() as connection:
            self.assertFalse(connection.execute("SELECT 1 FROM sqlite_schema WHERE name='connections'").fetchone())

    def test_club_and_tournament_ownership(self):
        base = "/api/community"
        club = self.alex.post(base + "/clubs", json={"name": "Badminton club", "sport": "badminton", "description": "Weekly games"})
        self.assertEqual(club.status_code, 201, club.text)
        club_id = club.json()["id"]
        self.assertEqual(self.sam.post(base + f"/clubs/{club_id}/join").status_code, 200)
        self.assertEqual(self.sam.delete(base + f"/clubs/{club_id}/join").status_code, 200)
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
