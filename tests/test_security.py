import unittest
from backend.accounts.security import hasher, password_hash, session_digest


class SecurityTests(unittest.TestCase):
    def test_password_hash_salt_and_verification(self):
        first = password_hash("example password")
        second = password_hash("example password")
        self.assertNotEqual(first, second)
        self.assertTrue(first.startswith("$argon2id$"))
        self.assertTrue(hasher.verify(first, "example password"))

    def test_sessions_store_digest(self):
        self.assertEqual(len(session_digest("test")), 64)
        self.assertNotEqual(session_digest("test"), session_digest("other"))
