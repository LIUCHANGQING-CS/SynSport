"""Session group chat access and unread state."""
import os
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from backend import app as application
from backend.accounts.security import COOKIE, issue_session

ORIGIN = "https://sports.test"
HEADERS = {"Origin": ORIGIN, "X-SynSport-Request": "1"}


class SessionChatTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(application, "database", Path(folder) / "chat.sqlite3"))
        self.enterContext(patch.dict(os.environ, {"SYNSPORT_APP_ORIGIN": ORIGIN}))
        application.initialize_database()
        self.owner = self.member("organizer@graduate.utm.my")
        self.player = self.member("player@graduate.utm.my")
        self.waiting = self.member("waiting@graduate.utm.my")
        start = datetime.now(ZoneInfo("Asia/Kuala_Lumpur")) + timedelta(days=2)
        session = {"title": "Chat game", "sport": "badminton", "skill": "all",
                   "starts_at": start.isoformat(), "ends_at": (start + timedelta(hours=1)).isoformat(),
                   "venue": "Court", "location": "Campus", "booking": "pending", "capacity": 1, "rules": ""}
        self.activity = self.owner.post("/api/sports/activities", json=session).json()["id"]
        self.path = f"/api/sports/group-chats/{self.activity}"

    def member(self, email):
        with application.db() as connection:
            account = connection.execute("INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'researcher')",
                                         (email, "fixture")).lastrowid
            connection.execute("INSERT INTO verified_emails VALUES(?,?)", (account, email))
            token = issue_session(connection, account)
        client = self.enterContext(TestClient(application.app, base_url=ORIGIN, headers=HEADERS))
        client.cookies.set(COOKIE, token)
        return client

    def test_chat_membership_unread_and_cancellation(self):
        self.assertEqual(self.owner.get(self.path).status_code, 404)
        self.owner.post(f"/api/sports/activities/{self.activity}/publish")
        self.assertEqual(self.player.post(f"/api/sports/activities/{self.activity}/rsvp").json()["status"], "confirmed")
        self.assertEqual(self.waiting.post(f"/api/sports/activities/{self.activity}/rsvp").json()["status"], "waitlisted")
        self.assertEqual(self.waiting.get(self.path).status_code, 404)
        self.assertEqual(self.waiting.post(self.path, json={"body": "No access"}).status_code, 404)
        self.assertEqual(self.player.post(self.path, json={"body": "  See you there  "}).status_code, 201)
        payload = {"body": "Practice starts at six", "client_nonce": "group-message-nonce-0001"}
        first = self.player.post(self.path, json=payload)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.json(), self.player.post(self.path, json=payload).json())
        self.assertEqual(self.player.post(self.path, json=payload | {"body": "Different"}).status_code, 409)
        self.assertEqual(self.player.post(self.path, json={"body": "   "}).status_code, 422)
        chat = self.owner.get("/api/sports/group-chats").json()["chats"][0]
        self.assertEqual(chat["unread"], 2)
        self.assertEqual(chat["member_count"], 2)
        self.assertEqual(chat["last"]["body"], "Practice starts at six")
        self.assertEqual(self.player.get("/api/sports/group-chats").json()["chats"][0]["unread"], 0)
        self.assertEqual(self.owner.get(self.path).json()["messages"][0]["body"], "See you there")
        self.assertEqual(self.owner.post(self.path + "/read").status_code, 200)
        self.assertEqual(self.owner.get("/api/sports/group-chats").json()["chats"][0]["unread"], 0)
        application.initialize_database()
        self.assertEqual(len(self.owner.get(self.path).json()["messages"]), 2)
        self.owner.post(f"/api/sports/activities/{self.activity}/cancel", json={"confirm": True})
        self.assertEqual(self.player.get(self.path).status_code, 200)
        self.assertEqual(self.player.post(self.path, json={"body": "Too late"}).status_code, 409)

    def test_leaving_session_removes_chat_access(self):
        self.owner.post(f"/api/sports/activities/{self.activity}/publish")
        self.player.post(f"/api/sports/activities/{self.activity}/rsvp")
        self.player.post(self.path, json={"body": "Hello"})
        self.player.delete(f"/api/sports/activities/{self.activity}/rsvp")
        self.assertEqual(self.player.get(self.path).status_code, 404)
        self.assertEqual(self.player.get("/api/sports/group-chats").json()["chats"], [])

    def test_organizer_announcements_and_notification_read(self):
        self.owner.post(f"/api/sports/activities/{self.activity}/publish")
        self.player.post(f"/api/sports/activities/{self.activity}/rsvp")
        self.assertEqual(self.player.post(self.path, json={"body": "Important", "announcement": True}).status_code, 403)
        result = self.owner.post(self.path, json={"body": "Court changed", "announcement": True})
        self.assertEqual(result.status_code, 201)
        self.assertEqual(self.player.get(self.path).json()["messages"][0]["kind"], "announcement")
        self.assertEqual(self.player.get("/api/community/notifications").json()["notifications"][0]["kind"], "group-announcement")
        self.player.post(self.path + "/read")
        self.assertIsNotNone(self.player.get("/api/community/notifications").json()["notifications"][0]["read_at"])


if __name__ == "__main__":
    unittest.main()
