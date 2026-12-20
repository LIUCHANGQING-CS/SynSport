"""The production administrator overview preserves legacy accounts without resetting credentials."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import app as application
from backend.accounts.security import password_hash

ORIGIN = "http://127.0.0.1:8176"
HEADERS = {"Origin": ORIGIN, "X-SynSport-Request": "1"}


class AdministratorCompatibilityTests(unittest.TestCase):
    def test_existing_admin_can_sign_in_without_deployment_password_reset(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(application, "database", Path(folder) / "admin.sqlite3"))
        self.enterContext(patch.dict(os.environ, {
            "SYNSPORT_ENV": "development", "SYNSPORT_APP_ORIGIN": ORIGIN,
            "SYNSPORT_SESSION_SECRET": "x" * 40, "SYNSPORT_DEV_BYPASS_CHALLENGE": "1",
            "SYNSPORT_ADMIN_USERNAME": "legacy-admin", "SYNSPORT_ADMIN_EMAIL": "admin@graduate.utm.my",
            "SYNSPORT_ADMIN_PASSWORD": "different deployment value",
        }))
        application.initialize_database()
        original_hash = password_hash("existing-admin-password")
        with application.db() as connection:
            admin_id = connection.execute(
                "INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'admin')",
                ("legacy-admin", original_hash),
            ).lastrowid
            connection.execute("INSERT INTO verified_emails VALUES(?,?)", (admin_id, "admin@graduate.utm.my"))
            student_id = connection.execute(
                "INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'researcher')",
                ("student", password_hash("student-password")),
            ).lastrowid
            connection.execute("INSERT INTO verified_emails VALUES(?,?)", (student_id, "student@graduate.utm.my"))
        application.initialize_database()
        with application.db() as connection:
            self.assertEqual(connection.execute("SELECT password_hash FROM accounts WHERE id=?", (admin_id,)).fetchone()[0], original_hash)

        with TestClient(application.app, base_url=ORIGIN, headers=HEADERS) as client:
            self.assertEqual(client.get("/api/admin2223/overview").status_code, 401)
            wrong = client.post("/api/admin2223/login", json={"username": "legacy-admin", "password": "wrong"})
            self.assertEqual(wrong.status_code, 401)
            signed_in = client.post("/api/admin2223/login", json={
                "username": "legacy-admin", "password": "existing-admin-password",
            })
            self.assertEqual(signed_in.status_code, 200, signed_in.text)
            overview = client.get("/api/admin2223/overview")
            self.assertEqual(overview.status_code, 200)
            self.assertEqual(overview.json()["accounts"], 2)

        with TestClient(application.app, base_url=ORIGIN, headers=HEADERS) as client:
            client.post("/api/auth/login", json={"email": "student@graduate.utm.my", "password": "student-password"})
            self.assertEqual(client.get("/api/admin2223/overview").status_code, 403)


if __name__ == "__main__":
    unittest.main()
