"""Core app regression tests: security headers, busy handler, admin access, and rate limits."""
import os
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import app as application
from backend.accounts.security import COOKIE, issue_session, password_hash, verify_login

ORIGIN = "https://sports.test"
HEADERS = {"Origin": ORIGIN, "X-SynSport-Request": "1"}
ADMIN_ENV = {
    "SYNSPORT_APP_ORIGIN": ORIGIN,
    "SYNSPORT_ADMIN_USERNAME": "synsport.admin",
    "SYNSPORT_ADMIN_PASSWORD": "StrongAdminPassword123!",
    "SYNSPORT_ADMIN_EMAIL": "admin@graduate.utm.my",
}


class BusyError(sqlite3.OperationalError):
    sqlite_errorcode = sqlite3.SQLITE_BUSY


class AppRegressionTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(application, "database", Path(folder) / "regression.sqlite3"))
        self.enterContext(patch.dict(os.environ, ADMIN_ENV))
        application.initialize_database()
        self.student_client = self.student("student@graduate.utm.my")
        self.anonymous = self.enterContext(TestClient(application.app, base_url=ORIGIN, follow_redirects=False))

    def student(self, email):
        with application.db() as connection:
            account_id = connection.execute(
                "INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'researcher')",
                (email, "fixture-hash"),
            ).lastrowid
            connection.execute("INSERT INTO verified_emails VALUES(?,?)", (account_id, email))
            token = issue_session(connection, account_id)
        client = self.enterContext(TestClient(application.app, base_url=ORIGIN, headers=HEADERS))
        client.cookies.set(COOKIE, token)
        return client

    def test_health_and_security_headers(self):
        res = self.anonymous.get("/api/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"status": "ok"})
        self.assertEqual(res.headers["cache-control"], "no-store")
        self.assertEqual(res.headers["x-content-type-options"], "nosniff")
        self.assertEqual(res.headers["referrer-policy"], "no-referrer")
        self.assertEqual(res.headers["x-frame-options"], "DENY")
        self.assertIn("default-src 'self'", res.headers["content-security-policy"])
        self.assertIn("frame-ancestors 'none'", res.headers["content-security-policy"])

    def test_database_busy_returns_503_with_retry_after(self):
        with patch.object(application, "db", side_effect=BusyError("database is locked")):
            res = self.student_client.get("/api/auth/me")
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.headers["retry-after"], "2")
        self.assertEqual(res.json()["detail"], "The database is busy. Please try again shortly.")

    def test_account_code_logout_and_audit_triggers(self):
        me = self.student_client.get("/api/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertTrue(me.json()["account_code"].startswith("SS"))
        self.assertEqual(me.json()["role"], "researcher")

        # Logout should fail if Origin does not match
        bad_logout = self.student_client.post("/api/auth/logout", headers={"Origin": "https://other.test"})
        self.assertEqual(bad_logout.status_code, 403)

        # Valid logout clears the active session
        ok_logout = self.student_client.post("/api/auth/logout")
        self.assertEqual(ok_logout.status_code, 200)
        self.assertFalse(ok_logout.json()["signed_in"])
        self.assertEqual(self.student_client.get("/api/auth/me").status_code, 401)

        # Audit table triggers must block updates and deletes
        with application.db() as connection:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("UPDATE audit SET detail='tampered'")
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("DELETE FROM audit")

    def test_admin_overview_counts_and_permissions(self):
        # Unauthenticated and regular student accounts cannot view admin overview
        self.assertEqual(self.anonymous.get("/api/admin2223/overview").status_code, 401)
        self.assertEqual(self.student_client.get("/api/admin2223/overview").status_code, 403)

        # Provisioned admin can read overview counts
        with application.db() as connection:
            admin_id = connection.execute(
                "SELECT id FROM accounts WHERE username=?",
                (ADMIN_ENV["SYNSPORT_ADMIN_USERNAME"],),
            ).fetchone()["id"]
            token = issue_session(connection, admin_id)

        admin_client = self.enterContext(TestClient(application.app, base_url=ORIGIN, headers=HEADERS))
        admin_client.cookies.set(COOKIE, token)

        overview = admin_client.get("/api/admin2223/overview")
        self.assertEqual(overview.status_code, 200)
        self.assertEqual(overview.json(), {
            "accounts": 2,
            "profiles": 0,
            "draft_sessions": 0,
            "published_sessions": 0,
            "cancelled_sessions": 0,
        })

    def test_login_rate_limit_blocks_after_8_failures(self):
        email = "ratelimit@graduate.utm.my"
        with application.db() as connection:
            account_id = connection.execute(
                "INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'researcher')",
                (email, password_hash("CorrectPass123!")),
            ).lastrowid
            connection.execute("INSERT INTO verified_emails VALUES(?,?)", (account_id, email))

        for _ in range(8):
            with application.db() as connection:
                token, status = verify_login(connection, email, "WrongPassword!", by_email=True)
            self.assertIsNone(token)
            self.assertEqual(status, 401)

        # 9th attempt is blocked with 429 even when using the right password
        with application.db() as connection:
            token, status = verify_login(connection, email, "CorrectPass123!", by_email=True)
        self.assertIsNone(token)
        self.assertEqual(status, 429)


if __name__ == "__main__":
    unittest.main()
