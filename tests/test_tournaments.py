"""Tournament lifecycle, ownership, registration, and concurrent capacity checks."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import app as application
from backend.routers import community
from backend.accounts.security import COOKIE, issue_session

ORIGIN = "https://sports.test"
HEADERS = {"Origin": ORIGIN, "X-SynSport-Request": "1"}
BASE = "/api/community/tournaments"


class TournamentTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(application, "database", Path(folder) / "tournaments.sqlite3"))
        self.enterContext(patch.dict(os.environ, {"SYNSPORT_APP_ORIGIN": ORIGIN, "SYNSPORT_REQUIRE_PERSISTENT_DB": "0"}))
        application.initialize_database()
        self.owner = self.member("owner@graduate.utm.my")
        self.one = self.member("one@graduate.utm.my")
        self.two = self.member("two@graduate.utm.my")
        self.three = self.member("three@graduate.utm.my")

    def member(self, email):
        with application.db() as connection:
            account = connection.execute("INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'researcher')", (email, "fixture")).lastrowid
            connection.execute("INSERT INTO verified_emails(account,email) VALUES(?,?)", (account, email))
            token = issue_session(connection, account)
        client = self.enterContext(TestClient(application.app, base_url=ORIGIN, headers=HEADERS))
        client.cookies.set(COOKIE, token)
        return client

    def payload(self, **changes):
        data = {"title": "Campus Open", "sport": "badminton", "venue": "UTM Sports Hall",
                "starts_at": "2030-01-10T10:00:00+08:00", "ends_at": "2030-01-10T14:00:00+08:00",
                "registration_deadline": "2030-01-09T10:00:00+08:00", "capacity": 2,
                "description": "Friendly tournament", "rules": "Bring a racket", "approval_required": False, "published": True}
        return {**data, **changes}

    def create(self, **changes):
        response = self.owner.post(BASE, json=self.payload(**changes))
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]

    def test_draft_publish_edit_delete_and_permissions(self):
        tournament = self.create(published=False)
        self.assertEqual(self.one.get(BASE).json()["total"], 0)
        self.assertEqual(self.one.get(f"{BASE}/{tournament}").status_code, 404)
        self.assertEqual(self.owner.get(BASE + "?status=draft").json()["total"], 1)
        self.assertEqual(self.one.post(f"{BASE}/{tournament}/publish").status_code, 404)
        self.assertEqual(self.one.put(f"{BASE}/{tournament}", json=self.payload()).status_code, 404)
        self.assertEqual(self.owner.put(f"{BASE}/{tournament}", json=self.payload(published=False, title="Edited Open")).status_code, 200)
        self.assertEqual(self.owner.post(f"{BASE}/{tournament}/publish").status_code, 200)
        self.assertEqual(self.one.get(BASE + "?q=edited&sport=badminton&status=upcoming").json()["total"], 1)
        self.assertEqual(self.owner.post(f"{BASE}/{tournament}/unpublish").status_code, 200)
        self.assertEqual(self.owner.delete(f"{BASE}/{tournament}").status_code, 200)
        self.assertEqual(self.owner.get(BASE).json()["total"], 0)

    def test_registration_capacity_deadline_and_details_privacy(self):
        tournament = self.create()
        self.assertEqual(self.owner.post(f"{BASE}/{tournament}/join").status_code, 409)
        self.assertEqual(self.one.post(f"{BASE}/{tournament}/join").status_code, 200)
        self.assertEqual(self.one.post(f"{BASE}/{tournament}/join").status_code, 409)
        self.assertEqual(self.two.post(f"{BASE}/{tournament}/join").status_code, 200)
        self.assertEqual(self.three.post(f"{BASE}/{tournament}/join").status_code, 409)
        self.assertEqual(self.one.get(f"{BASE}/{tournament}").json()["entries"], 2)
        self.assertNotIn("participants", self.one.get(f"{BASE}/{tournament}").json())
        self.assertEqual(len(self.owner.get(f"{BASE}/{tournament}").json()["participants"]), 2)
        self.assertEqual(self.owner.put(f"{BASE}/{tournament}", json=self.payload(capacity=1)).status_code, 422)
        self.assertEqual(self.owner.post(f"{BASE}/{tournament}/unpublish").status_code, 409)
        self.assertEqual(self.one.delete(f"{BASE}/{tournament}/join").status_code, 200)
        self.assertEqual(self.three.post(f"{BASE}/{tournament}/join").status_code, 200)
        self.assertEqual(self.owner.get(f"{BASE}/{tournament}").json()["entries"], 2)
        self.assertEqual(self.owner.get(BASE + "/stats").json()["upcoming"], 1)
        self.assertEqual(self.one.get(BASE + "?mine=joined").json()["total"], 0)
        self.assertEqual(self.two.get(BASE + "?mine=joined").json()["total"], 1)

    def test_approval_notifications_and_cancel(self):
        tournament = self.create(approval_required=True)
        code = self.one.get("/api/auth/me").json()["account_code"]
        self.assertEqual(self.one.post(f"{BASE}/{tournament}/join").json()["status"], "pending")
        self.assertEqual(self.owner.get(f"{BASE}/{tournament}").json()["entries"], 0)
        self.assertEqual(self.two.post(f"{BASE}/{tournament}/registrations/{code}/decision", json={"approved": True}).status_code, 404)
        self.assertEqual(self.owner.post(f"{BASE}/{tournament}/registrations/{code}/decision", json={"approved": True}).json()["status"], "approved")
        self.assertEqual(self.one.get(f"{BASE}/{tournament}").json()["my_registration"], "approved")
        self.assertEqual(self.owner.post(f"{BASE}/{tournament}/announce", json={"message": "Court 2 at 10:00"}).json()["notified"], 1)
        self.assertTrue(self.one.get("/api/community/notifications").json()["notifications"])
        self.assertEqual(self.owner.post(f"{BASE}/{tournament}/cancel").status_code, 200)
        self.assertEqual(self.two.post(f"{BASE}/{tournament}/join").status_code, 404)
        self.assertEqual(self.one.delete(f"{BASE}/{tournament}/join").status_code, 409)

    def test_concurrent_last_place(self):
        tournament = self.create()
        self.assertEqual(self.one.post(f"{BASE}/{tournament}/join").status_code, 200)
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda client: client.post(f"{BASE}/{tournament}/join").status_code, (self.two, self.three)))
        self.assertEqual(sorted(responses), [200, 409])
        self.assertEqual(self.owner.get(f"{BASE}/{tournament}").json()["entries"], 2)

    def test_capacity_cannot_drop_below_confirmed_entries(self):
        tournament = self.create(capacity=3)
        for client in (self.one, self.two, self.three):
            self.assertEqual(client.post(f"{BASE}/{tournament}/join").status_code, 200)
        self.assertEqual(self.owner.put(f"{BASE}/{tournament}", json=self.payload(capacity=2)).status_code, 409)
        self.assertEqual(self.owner.get(f"{BASE}/{tournament}").json()["capacity"], 3)

    def test_migration_is_repeatable_and_history_remains(self):
        tournament = self.create()
        self.assertEqual(self.one.post(f"{BASE}/{tournament}/join").status_code, 200)
        application.initialize_database()
        application.initialize_database()
        self.assertEqual(self.owner.get(f"{BASE}/{tournament}").json()["entries"], 1)
        with application.db() as connection:
            self.assertEqual(connection.execute("SELECT status FROM tournament_entries WHERE tournament=?", (tournament,)).fetchone()[0], "approved")

    def test_old_tournament_schema_keeps_existing_rows(self):
        connection = sqlite3.connect(":memory:")
        self.addCleanup(connection.close)
        connection.row_factory = sqlite3.Row
        connection.executescript("CREATE TABLE accounts(id INTEGER PRIMARY KEY); CREATE TABLE account_numbers(account_id INTEGER PRIMARY KEY, number INTEGER, code TEXT);" + community.SCHEMA)
        connection.execute("INSERT INTO accounts(id) VALUES(1)")
        connection.execute("INSERT INTO accounts(id) VALUES(2)")
        connection.execute("INSERT INTO account_numbers VALUES(1,1,'SS0001')")
        connection.execute("INSERT INTO account_numbers VALUES(2,2,'SS0002')")
        connection.execute("INSERT INTO tournaments(owner,title,sport,venue,starts_at,capacity,description) VALUES(1,'Historical Cup','badminton','Old Hall',1890000000,8,'Retain me')")
        connection.execute("INSERT INTO tournament_entries(tournament,account) VALUES(1,2)")
        community.migrate_tournaments(connection)
        community.migrate_tournaments(connection)
        event = connection.execute("SELECT title,venue,publication FROM tournaments WHERE id=1").fetchone()
        self.assertEqual(tuple(event), ("Historical Cup", "Old Hall", "published"))
        self.assertEqual(connection.execute("SELECT status FROM tournament_entries WHERE tournament=1 AND account=2").fetchone()[0], "approved")

    def test_status_sort_pagination_and_deadline(self):
        first = self.create(title="First Open")
        self.create(title="Second Open", starts_at="2030-02-10T10:00:00+08:00", ends_at="2030-02-10T14:00:00+08:00",
                    registration_deadline="2030-02-09T10:00:00+08:00")
        page = self.one.get(BASE + "?sort=latest&page_size=1&page=1").json()
        self.assertEqual(page["total"], 2)
        self.assertEqual(page["tournaments"][0]["title"], "Second Open")
        self.assertEqual(self.one.get(BASE + "?sort=latest&page_size=1&page=2").json()["tournaments"][0]["title"], "First Open")
        with application.db() as connection:
            connection.execute("UPDATE tournaments SET registration_deadline=? WHERE id=?", (int(datetime.now(timezone.utc).timestamp()) - 1, first))
        self.assertEqual(self.one.get(f"{BASE}/{first}").json()["registration_status"], "closed")
        self.assertEqual(self.one.post(f"{BASE}/{first}/join").status_code, 409)
        self.assertEqual(self.one.get(BASE + "?status=registration_open").json()["total"], 1)

    def test_approval_rejection_and_schedule_notifications(self):
        tournament = self.create(approval_required=True)
        code = self.one.get("/api/auth/me").json()["account_code"]
        self.assertEqual(self.one.post(f"{BASE}/{tournament}/join").json()["status"], "pending")
        self.assertEqual(self.owner.post(f"{BASE}/{tournament}/registrations/{code}/decision", json={"approved": False}).json()["status"], "rejected")
        self.assertEqual(self.one.get(f"{BASE}/{tournament}").json()["my_registration"], "rejected")
        self.assertEqual(self.one.post(f"{BASE}/{tournament}/join").status_code, 409)
        self.assertEqual(self.two.post(f"{BASE}/{tournament}/join").status_code, 200)
        updated = self.payload(approval_required=True, venue="Court 3")
        self.assertEqual(self.owner.put(f"{BASE}/{tournament}", json=updated).status_code, 200)
        notices = self.two.get("/api/community/notifications").json()["notifications"]
        self.assertTrue(any("schedule or venue was updated" in item["text"] for item in notices))

    def test_approval_rechecks_capacity(self):
        tournament = self.create(approval_required=True)
        codes = []
        for client in (self.one, self.two, self.three):
            self.assertEqual(client.post(f"{BASE}/{tournament}/join").json()["status"], "pending")
            codes.append(client.get("/api/auth/me").json()["account_code"])
        for code in codes[:2]:
            self.assertEqual(self.owner.post(f"{BASE}/{tournament}/registrations/{code}/decision", json={"approved": True}).status_code, 200)
        self.assertEqual(self.owner.post(f"{BASE}/{tournament}/registrations/{codes[2]}/decision", json={"approved": True}).status_code, 409)
        self.assertEqual(self.owner.get(f"{BASE}/{tournament}").json()["entries"], 2)


if __name__ == "__main__":
    unittest.main()
