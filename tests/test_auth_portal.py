"""Sprint 1 authentication and clean database checks."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import app as application
from backend import auth_portal as portal

ORIGIN = "https://sports.test"
HEADERS = {"Origin": ORIGIN, "X-SynSport-Request": "1"}
VERIFIED = {"success": True, "hostname": "sports.test", "action": "research_auth"}


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(application, "database", Path(folder) / "synsport.sqlite3"))
        self.enterContext(patch.dict(os.environ, {
            "SYNSPORT_ENV": "production", "SYNSPORT_APP_ORIGIN": ORIGIN,
            "SYNSPORT_SESSION_SECRET": "p" * 64,
            "SYNSPORT_TURNSTILE_SITE_KEY": "site", "SYNSPORT_TURNSTILE_SECRET_KEY": "secret",
            "SYNSPORT_TURNSTILE_HOSTNAME": "sports.test",
            "SYNSPORT_SMTP_HOST": "smtp.test", "SYNSPORT_SMTP_FROM": "support@sports.test",
            "SYNSPORT_SMTP_USERNAME": "support@sports.test", "SYNSPORT_SMTP_PASSWORD": "test-only",
        }))
        application.initialize_database()
        self.client = self.enterContext(TestClient(application.app, base_url=ORIGIN, follow_redirects=False))
        self.challenge_number = 0

    def post(self, path, **data):
        self.challenge_number += 1
        with patch.object(portal, "provider_post", return_value=VERIFIED):
            return self.client.post("/api/auth/" + path, headers=HEADERS, json={"challenge": str(self.challenge_number), **data})

    def test_database_has_current_feature_tables(self):
        with application.db() as connection:
            tables = {row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        self.assertEqual(tables, {
            "accounts", "account_numbers", "verified_emails", "sessions", "login_limits", "audit",
            "auth_links", "auth_throttle", "challenge_receipts", "signup_links", "profiles",
            "sports", "availability", "activities", "participants", "profile_contacts", "profile_avatars",
            "tickets", "ticket_messages", "ticket_files", "member_settings", "connections", "messages",
            "alerts", "clubs", "club_members", "tournaments", "tournament_entries",
        })
        self.assertEqual(application.database.name, "synsport.sqlite3")

    def test_registration_login_and_reset(self):
        email = "player@graduate.utm.my"
        self.assertEqual(self.post("register/link", email="other@example.org").status_code, 422)
        self.assertEqual(self.post("register/link", email="player@utm.my").status_code, 422)
        self.assertEqual(self.post("register/link", email="player@sub.graduate.utm.my").status_code, 422)
        with patch.object(portal, "send_registration") as delivered:
            self.assertEqual(self.post("register/link", email=email).status_code, 202)
            token = delivered.call_args.args[1]
        password = "initial-passphrase"
        self.assertEqual(self.post("register/activate", token=token, password=password,
                                   confirm_password="different-password").status_code, 422)
        created = self.post("register/activate", token=token, password=password,
                            confirm_password=password)
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(created.json()["account_id"], "SS0001")
        self.assertEqual(self.post("register/activate", token=token, password=password,
                                   confirm_password=password).status_code, 422)
        self.assertEqual(self.post("login", email=email, password=password).status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").json()["account_code"], "SS0001")
        self.assertEqual(self.client.post("/api/auth/logout", headers=HEADERS).status_code, 200)
        with patch.object(portal, "send_reset") as delivered:
            self.assertEqual(self.post("reset/request", email=email).status_code, 202)
            reset_token = delivered.call_args.args[1]
        new_password = "new-secure-passphrase"
        self.assertEqual(self.post("reset/complete", token=reset_token, password=new_password,
                                   confirm_password=new_password).status_code, 200)
        self.assertEqual(self.post("reset/complete", token=reset_token, password=new_password,
                                   confirm_password=new_password).status_code, 422)
        self.assertEqual(self.post("login", email=email, password=password).status_code, 401)
        self.assertEqual(self.post("login", email=email, password=new_password).status_code, 200)

    def test_email_delivery_failure_does_not_leave_usable_link(self):
        with patch.object(portal, "send_registration", side_effect=portal.MailDeliveryError):
            response = self.post("register/link", email="failed@graduate.utm.my")
        self.assertEqual(response.status_code, 503)
        with application.db() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM signup_links").fetchone()[0], 0)

    def test_registration_link_can_only_be_sent_every_30_seconds(self):
        email = "cooldown@graduate.utm.my"
        with patch.object(portal, "send_registration") as delivered:
            self.assertEqual(self.post("register/link", email=email).status_code, 202)
            response = self.post("register/link", email=email)
            self.assertEqual(response.status_code, 429)
            self.assertEqual(response.headers["Retry-After"], "30")
            self.assertEqual(delivered.call_count, 1)
            with application.db() as connection:
                connection.execute("UPDATE signup_links SET expires=expires-30 WHERE email=?", (email,))
            self.assertEqual(self.post("register/link", email=email).status_code, 202)
            self.assertEqual(delivered.call_count, 2)

    def test_reset_delivery_failure_cleans_link(self):
        email = "reset@graduate.utm.my"
        with application.db() as connection:
            account = connection.execute("INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'researcher')",
                                         ("reset-fixture", "unused")).lastrowid
            connection.execute("INSERT INTO verified_emails VALUES(?,?)", (account, email))
        with patch.object(portal, "send_reset", side_effect=portal.MailDeliveryError):
            response = self.post("reset/request", email=email)
        self.assertEqual(response.status_code, 503)
        with application.db() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM auth_links WHERE purpose='reset'").fetchone()[0], 0)

    def test_challenge_is_required(self):
        self.assertEqual(self.client.post("/api/auth/login", json={
            "email": "player@graduate.utm.my", "password": "password"}).status_code, 403)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
