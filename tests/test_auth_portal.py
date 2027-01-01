"""Sprint 1 authentication and clean database checks."""
import os
import sqlite3
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import app as application
from backend.accounts import auth_portal as portal, security
from backend.accounts.security import session_digest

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

    def test_local_dev_challenge_bypass_is_restricted_to_loopback(self):
        local = "http://127.0.0.1:8176"
        with patch.dict(os.environ, {
            "SYNSPORT_ENV": "development", "SYNSPORT_APP_ORIGIN": local,
            "SYNSPORT_TURNSTILE_HOSTNAME": "127.0.0.1", "SYNSPORT_DEV_BYPASS_CHALLENGE": "1",
        }):
            config = portal.provider_config()
            self.assertTrue(config["challenge_bypass"])
            self.assertEqual(config["site_key"], "")
            with TestClient(application.app, base_url=local) as local_client:
                wrong_origin = local_client.post("/api/auth/login", headers={
                    "Origin": "https://foreign.test", "X-SynSport-Request": "1"},
                    json={"email": "missing@graduate.utm.my", "password": "wrong"})
                self.assertEqual(wrong_origin.status_code, 403)
                response = local_client.post("/api/auth/login", headers={
                    "Origin": local, "X-SynSport-Request": "1"},
                    json={"email": "missing@graduate.utm.my", "password": "wrong"})
                self.assertEqual(response.status_code, 401)
        with patch.dict(os.environ, {"SYNSPORT_DEV_BYPASS_CHALLENGE": "1"}):
            self.assertFalse(portal.provider_config()["challenge_bypass"])
        with patch.dict(os.environ, {"SYNSPORT_ENV": "development", "SYNSPORT_APP_ORIGIN": "https://sports.test",
                                  "SYNSPORT_DEV_BYPASS_CHALLENGE": "1"}):
            self.assertFalse(portal.provider_config()["challenge_bypass"])

    def test_database_has_current_feature_tables(self):
        with application.db() as connection:
            tables = {row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        self.assertEqual(tables, {
            "accounts", "account_numbers", "verified_emails", "sessions", "login_limits", "audit",
            "auth_links", "auth_throttle", "challenge_receipts", "signup_links", "profiles",
            "sports", "availability", "activities", "participants", "activity_waitlist", "attendance_records", "attendance_events", "session_chat_messages", "session_chat_reads", "profile_contacts", "profile_avatars",
            "tickets", "ticket_messages", "ticket_files", "member_settings", "messages",
            "alerts", "clubs", "club_members", "tournaments", "tournament_entries", "reports",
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
        self.assertTrue(created.json()["signed_in"])
        self.assertEqual(self.client.get("/api/auth/me").json()["account_code"], "SS0001")
        self.assertEqual(self.post("register/activate", token=token, password=password,
                                   confirm_password=password).status_code, 422)
        self.assertEqual(self.client.post("/api/auth/logout", headers=HEADERS).status_code, 200)
        with TestClient(application.app, base_url=ORIGIN, follow_redirects=False) as fresh:
            with patch.object(portal, "provider_post", return_value=VERIFIED):
                rejected = fresh.post("/api/auth/login", headers=HEADERS, json={
                    "challenge": "wrong-password", "email": email, "password": "incorrect-password"})
                self.assertEqual(rejected.status_code, 401)
                accepted = fresh.post("/api/auth/login", headers=HEADERS, json={
                    "challenge": "fresh-login", "email": f" {email.upper()} ", "password": password})
                self.assertEqual(accepted.status_code, 200)
                self.assertEqual(fresh.get("/api/auth/me").json()["account_code"], "SS0001")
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

    def test_legacy_link_survives_migration_and_failed_resend(self):
        email = "existing@graduate.utm.my"
        token = "x" * 43
        with application.db() as connection:
            connection.execute("DROP TABLE signup_links")
            connection.execute("""CREATE TABLE signup_links (
                email TEXT PRIMARY KEY, digest TEXT NOT NULL UNIQUE, expires INTEGER NOT NULL)""")
            connection.execute("INSERT INTO signup_links VALUES(?,?,unixepoch()+60)",
                               (email, session_digest(token)))
        application.initialize_database()
        application.initialize_database()
        with patch.object(portal, "send_registration", side_effect=portal.MailDeliveryError):
            self.assertEqual(self.post("register/link", email=email.upper()).status_code, 503)
        password = "registration-password"
        self.assertEqual(self.post("register/activate", token=token, password=password,
                                   confirm_password=password).status_code, 201)

    def test_parallel_registrations_and_competing_links_create_unique_accounts(self):
        password = "registration-password"
        first = "first@graduate.utm.my"
        second = "second@graduate.utm.my"
        base = "/api/auth/register/"
        with ThreadPoolExecutor(max_workers=3) as executor, \
                patch.object(portal, "provider_post", return_value=VERIFIED), \
                patch.object(portal, "send_registration") as sent:
            def request_link(email):
                return self.client.post(base + "link", headers=HEADERS,
                                        json={"email": email, "challenge": email})
            self.assertEqual(list(executor.map(lambda email: request_link(email).status_code,
                                               (first, second))), [202, 202])
            with application.db() as connection:
                connection.execute("UPDATE signup_links SET expires=expires-31 WHERE email=?", (first,))
            self.assertEqual(request_link(first.upper()).status_code, 202)
            self.assertEqual(sent.call_count, 3)

            def activate(item):
                index, call = item
                token = call.args[1]
                return self.client.post(base + "activate", headers=HEADERS, json={
                    "challenge": f"activate-{index}", "token": token, "password": password,
                    "confirm_password": password,
                })
            results = list(executor.map(activate, enumerate(sent.call_args_list)))
        self.assertEqual(sorted(result.status_code for result in results), [201, 201, 422])
        self.assertEqual(len({result.json()["account_id"] for result in results if result.status_code == 201}), 2)
        with application.db() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM signup_links").fetchone()[0], 0)
            self.assertEqual(connection.execute("SELECT count(*) FROM verified_emails").fetchone()[0], 2)
            self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_multiple_users_verify_passwords_without_holding_the_write_lock(self):
        password = "registration-password"
        addresses = ("first@graduate.utm.my", "second@graduate.utm.my")
        hashed = security.password_hash(password)
        with application.db() as connection:
            for email in addresses:
                account = connection.execute(
                    "INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'researcher')",
                    (email, hashed),
                ).lastrowid
                connection.execute("INSERT INTO verified_emails VALUES(?,?)", (account, email))

        together = Barrier(2)
        verify = security.hasher.verify

        def parallel_verify(stored, supplied):
            together.wait(timeout=5)
            return verify(stored, supplied)

        def sign_in(email):
            with application.db() as connection:
                return security.verify_login(connection, email, password, by_email=True)

        with patch.object(type(security.hasher), "verify", side_effect=parallel_verify):
            with ThreadPoolExecutor(max_workers=2) as executor:
                sessions = list(executor.map(sign_in, addresses))
        self.assertEqual([status for _, status in sessions], [200, 200])
        self.assertEqual(len({token for token, _ in sessions}), 2)

    def test_login_cannot_create_session_after_concurrent_password_change(self):
        email = "password-race@graduate.utm.my"
        password = "registration-password"
        replacement = security.password_hash("different-registration-password")
        with application.db() as connection:
            account = connection.execute(
                "INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'researcher')",
                (email, security.password_hash(password)),
            ).lastrowid
            connection.execute("INSERT INTO verified_emails VALUES(?,?)", (account, email))

        verify = security.hasher.verify

        def verify_while_password_changes(stored, supplied):
            if stored != replacement:
                with closing(sqlite3.connect(application.database, timeout=0.2)) as writer, writer:
                    writer.execute("UPDATE accounts SET password_hash=? WHERE id=?", (replacement, account))
            return verify(stored, supplied)

        with patch.object(type(security.hasher), "verify", side_effect=verify_while_password_changes):
            with application.db() as connection:
                self.assertEqual(security.verify_login(connection, email, password, by_email=True), (None, 401))
        with application.db() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM sessions").fetchone()[0], 0)
