"""Support ticket lifecycle, permissions, and attachment validation tests."""
import base64
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from backend import app as application
from backend.accounts.security import COOKIE, issue_session

ORIGIN = "https://sports.test"
HEADERS = {"Origin": ORIGIN, "X-SynSport-Request": "1"}


def make_png_base64():
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), color="blue").save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


class TicketTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(application, "database", Path(folder) / "tickets.sqlite3"))
        self.enterContext(patch.dict(os.environ, {"SYNSPORT_APP_ORIGIN": ORIGIN}))
        application.initialize_database()
        self.alice = self.account("alice@graduate.utm.my")
        self.bob = self.account("bob@graduate.utm.my")
        self.admin = self.account("admin@graduate.utm.my", role="admin")
        self.anonymous = self.enterContext(TestClient(application.app, base_url=ORIGIN, follow_redirects=False))

    def account(self, email, role="researcher"):
        with application.db() as connection:
            account_id = connection.execute(
                "INSERT INTO accounts(username,password_hash,role) VALUES(?,?,?)",
                (email, "fixture-hash", role),
            ).lastrowid
            connection.execute("INSERT INTO verified_emails VALUES(?,?)", (account_id, email))
            token = issue_session(connection, account_id)
        client = self.enterContext(TestClient(application.app, base_url=ORIGIN, headers=HEADERS))
        client.cookies.set(COOKIE, token)
        return client

    def test_create_view_and_reply_ticket(self):
        created = self.alice.post("/api/tickets", json={
            "title": "Court booking issue",
            "body": "Cannot find Court 2 on the schedule.",
        })
        self.assertEqual(created.status_code, 201, created.text)
        number = created.json()["number"]
        self.assertEqual(number, "TK000001")

        listed = self.alice.get("/api/tickets")
        self.assertEqual(listed.status_code, 200)
        tickets = listed.json()["tickets"]
        self.assertEqual(len(tickets), 1)
        self.assertEqual(tickets[0]["number"], number)
        self.assertEqual(tickets[0]["message_count"], 1)

        # Normal students cannot view all users' tickets
        self.assertEqual(self.alice.get("/api/tickets", params={"scope": "all"}).status_code, 403)

        detail = self.alice.get(f"/api/tickets/{number}")
        self.assertEqual(detail.status_code, 200)
        self.assertTrue(detail.json()["owner"])
        self.assertEqual(len(detail.json()["messages"]), 1)
        self.assertTrue(detail.json()["messages"][0]["mine"])

        reply = self.alice.post(f"/api/tickets/{number}/messages", json={"body": "Still happening today."})
        self.assertEqual(reply.status_code, 201)
        self.assertEqual(len(self.alice.get(f"/api/tickets/{number}").json()["messages"]), 2)

    def test_ticket_privacy_and_admin_support_reply(self):
        number = self.alice.post("/api/tickets", json={
            "title": "Profile update bug",
            "body": "My sports skill level did not save.",
        }).json()["number"]

        # Another student should not see or reply to Alice's ticket
        self.assertEqual(self.bob.get(f"/api/tickets/{number}").status_code, 404)
        self.assertEqual(self.bob.post(f"/api/tickets/{number}/messages", json={"body": "Hello"}).status_code, 404)

        # Anonymous access checks
        self.assertEqual(self.anonymous.get("/api/tickets").status_code, 401)
        self.assertEqual(self.anonymous.post("/api/tickets", json={"title": "Help", "body": "Need help."}).status_code, 403)
        self.assertEqual(
            self.anonymous.post("/api/tickets", headers=HEADERS, json={"title": "Help", "body": "Need help."}).status_code,
            401,
        )

        # Admin can view all tickets and reply as Support
        all_tickets = self.admin.get("/api/tickets", params={"scope": "all"})
        self.assertEqual(all_tickets.status_code, 200)
        self.assertEqual(len(all_tickets.json()["tickets"]), 1)

        admin_view = self.admin.get(f"/api/tickets/{number}")
        self.assertEqual(admin_view.status_code, 200)
        self.assertFalse(admin_view.json()["owner"])

        admin_reply = self.admin.post(f"/api/tickets/{number}/messages", json={"body": "We are checking this now."})
        self.assertEqual(admin_reply.status_code, 201)

        messages = self.alice.get(f"/api/tickets/{number}").json()["messages"]
        self.assertEqual(messages[1]["author"], "Support")
        self.assertFalse(messages[1]["mine"])

        # Alice should receive a notification for the admin reply
        alerts = self.alice.get("/api/community/notifications").json()["notifications"]
        self.assertEqual(alerts[0]["kind"], "ticket")
        self.assertIn(number, alerts[0]["text"])

    def test_attachments_upload_download_and_validation(self):
        pdf_bytes = b"%PDF-1.4\nSynSport test receipt"
        pdf_data = base64.b64encode(pdf_bytes).decode("ascii")

        created = self.alice.post("/api/tickets", json={
            "title": "Receipt upload",
            "body": "Attached my court booking receipt.",
            "attachment": {"name": "receipt.pdf", "mime": "application/pdf", "data": pdf_data},
        })
        self.assertEqual(created.status_code, 201, created.text)
        number = created.json()["number"]

        attachment = self.alice.get(f"/api/tickets/{number}").json()["messages"][0]["attachment"]
        self.assertEqual(attachment["name"], "receipt.pdf")
        self.assertEqual(attachment["size"], len(pdf_bytes))

        # Owner can download; another student cannot
        download = self.alice.get(f"/api/tickets/{number}/files/{attachment['id']}")
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download.content, pdf_bytes)
        self.assertEqual(download.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(self.bob.get(f"/api/tickets/{number}/files/{attachment['id']}").status_code, 404)
        self.assertEqual(self.alice.get(f"/api/tickets/{number}/files/9999").status_code, 404)

        # Valid PNG attachment in reply
        png_reply = self.alice.post(f"/api/tickets/{number}/messages", json={
            "body": "Here is the screenshot.",
            "attachment": {"name": "screen.png", "mime": "image/png", "data": make_png_base64()},
        })
        self.assertEqual(png_reply.status_code, 201, png_reply.text)

        # Invalid attachments should be rejected with 422
        bad_attachments = [
            {"name": "fake.pdf", "mime": "application/pdf", "data": base64.b64encode(b"not a pdf").decode("ascii")},
            {"name": "notes.txt", "mime": "text/plain", "data": base64.b64encode(b"hello").decode("ascii")},
            {"name": "../receipt.pdf", "mime": "application/pdf", "data": pdf_data},
        ]
        for bad in bad_attachments:
            res = self.alice.post(f"/api/tickets/{number}/messages", json={"body": "Bad file", "attachment": bad})
            self.assertEqual(res.status_code, 422)

    def test_invalid_inputs_and_ticket_numbers(self):
        # Blank or too-short title/body
        self.assertEqual(self.alice.post("/api/tickets", json={"title": "   ", "body": "Valid body"}).status_code, 422)
        self.assertEqual(self.alice.post("/api/tickets", json={"title": "Ok title", "body": "ab"}).status_code, 422)

        number = self.alice.post("/api/tickets", json={"title": "Valid title", "body": "Valid body text"}).json()["number"]
        self.assertEqual(self.alice.post(f"/api/tickets/{number}/messages", json={"body": "   "}).status_code, 422)

        # Invalid or missing ticket numbers
        self.assertEqual(self.alice.get("/api/tickets/TK123").status_code, 404)
        self.assertEqual(self.alice.get("/api/tickets/INVALID").status_code, 404)
        self.assertEqual(self.alice.get("/api/tickets/TK999999").status_code, 404)


if __name__ == "__main__":
    unittest.main()
