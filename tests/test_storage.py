import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from backend import app as application, storage


class PersistentStorageTests(TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.database = folder / "synsport.sqlite3"
        self.enterContext(patch.object(application, "database", self.database))
        self.enterContext(patch.object(storage, "DATA_DIRECTORY", folder))
        self.enterContext(patch.object(storage, "DATABASE_FILE", self.database))
        self.mount = f"31 21 8:1 /docker/volume {folder} rw - ext4 /dev/test rw\n"
        self.mount_info = self.enterContext(patch.object(Path, "read_text", return_value=self.mount))
        self.enterContext(patch.dict(os.environ, {"SYNSPORT_REQUIRE_PERSISTENT_DB": "1"}))

    def test_missing_mount_and_missing_database_fail_closed(self):
        self.mount_info.return_value = self.mount.replace(" rw ", " ro ")
        with self.assertRaisesRegex(RuntimeError, "Missing writable persistent mount"):
            application.initialize_database()
        self.mount_info.return_value = self.mount
        with self.assertRaisesRegex(RuntimeError, "database is missing or empty"):
            application.initialize_database()
        self.assertFalse(self.database.exists())
        self.assertEqual(application.health().status_code, 503)
        self.assertFalse(self.database.exists())

    def test_explicit_provisioning_is_exclusive_and_startup_preserves_data(self):
        storage.provision()
        with application.db() as db:
            db.execute("INSERT INTO accounts(username,password_hash,role) VALUES('fixture','test-only','researcher')")
        with self.assertRaises(FileExistsError):
            storage.provision()
        application.initialize_database()
        with application.db() as db:
            self.assertEqual(db.execute("SELECT username FROM accounts").fetchone()[0], "fixture")
            self.assertEqual(db.execute("PRAGMA quick_check").fetchone()[0], "ok")

    def test_wrong_database_is_left_untouched(self):
        with application.db(create=True) as db:
            db.execute("CREATE TABLE unrelated(id INTEGER)")
        before = self.database.read_bytes()
        with self.assertRaisesRegex(RuntimeError, "not a SynSport database"):
            application.initialize_database()
        self.assertEqual(self.database.read_bytes(), before)
