"""Profile avatar upload, image validation, and contact privacy tests."""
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
BASE_PROFILE = {
    "display_name": "Campus Player",
    "visibility": "members",
    "share_availability": False,
    "preferences": [{"sport": "badminton", "skill": "intermediate"}],
    "availability": [],
}


def make_image_bytes(fmt="JPEG", size=(256, 256), color="green"):
    buf = io.BytesIO()
    Image.new("RGB", size, color=color).save(buf, format=fmt)
    return buf.getvalue()


def to_base64(raw):
    return base64.b64encode(raw).decode("ascii")


class ProfileMediaTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(application, "database", Path(folder) / "profile_media.sqlite3"))
        self.enterContext(patch.dict(os.environ, {"SYNSPORT_APP_ORIGIN": ORIGIN}))
        application.initialize_database()
        self.owner = self.student("owner@graduate.utm.my")
        self.member = self.student("member@graduate.utm.my")
        self.other = self.student("external@example.org")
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

    def test_avatar_requires_profile_and_lifecycle(self):
        jpg_bytes = make_image_bytes("JPEG", (256, 256))
        payload = {"data": to_base64(jpg_bytes)}

        # Uploading an avatar before creating a profile should return 409
        self.assertEqual(self.owner.put("/api/sports/profiles/me/avatar", json=payload).status_code, 409)

        # Save profile first, then upload avatar
        self.assertEqual(self.owner.put("/api/sports/profiles/me", json=BASE_PROFILE).status_code, 200)
        uploaded = self.owner.put("/api/sports/profiles/me/avatar", json=payload)
        self.assertEqual(uploaded.status_code, 200, uploaded.text)
        self.assertEqual(uploaded.json()["avatar_url"], "/api/sports/profiles/me/avatar")

        # Owner can read own avatar URL and image bytes
        own_profile = self.owner.get("/api/sports/profiles/me").json()["profile"]
        self.assertEqual(own_profile["avatar_url"], "/api/sports/profiles/me/avatar")

        own_img = self.owner.get("/api/sports/profiles/me/avatar")
        self.assertEqual(own_img.status_code, 200)
        self.assertEqual(own_img.headers["content-type"], "image/jpeg")
        self.assertEqual(own_img.headers["cache-control"], "private, no-store")
        self.assertEqual(own_img.content, jpg_bytes)

        # Another verified student can view the avatar via account_code
        code = self.owner.get("/api/auth/me").json()["account_code"]
        member_view = self.member.get(f"/api/sports/profiles/{code}").json()["profile"]
        self.assertEqual(member_view["avatar_url"], f"/api/sports/profiles/{code}/avatar")

        member_img = self.member.get(f"/api/sports/profiles/{code}/avatar")
        self.assertEqual(member_img.status_code, 200)
        self.assertEqual(member_img.content, jpg_bytes)

        # Removing the avatar clears both endpoints
        removed = self.owner.delete("/api/sports/profiles/me/avatar")
        self.assertEqual(removed.status_code, 200)
        self.assertIsNone(removed.json()["avatar_url"])
        self.assertEqual(self.owner.get("/api/sports/profiles/me/avatar").status_code, 404)
        self.assertEqual(self.member.get(f"/api/sports/profiles/{code}/avatar").status_code, 404)

    def test_avatar_privacy_and_access_control(self):
        private_profile = BASE_PROFILE | {"visibility": "private"}
        self.assertEqual(self.owner.put("/api/sports/profiles/me", json=private_profile).status_code, 200)

        jpg_payload = {"data": to_base64(make_image_bytes("JPEG", (256, 256)))}
        self.assertEqual(self.owner.put("/api/sports/profiles/me/avatar", json=jpg_payload).status_code, 200)

        code = self.owner.get("/api/auth/me").json()["account_code"]

        # Owner can still view own avatar, but other students are blocked when private
        self.assertEqual(self.owner.get(f"/api/sports/profiles/{code}/avatar").status_code, 200)
        self.assertEqual(self.member.get(f"/api/sports/profiles/{code}/avatar").status_code, 404)
        self.assertEqual(self.member.get("/api/sports/profiles/SS9999/avatar").status_code, 404)

        # Non-UTM email, unauthenticated, and bad origin checks
        self.assertEqual(self.other.get(f"/api/sports/profiles/{code}/avatar").status_code, 403)
        self.assertEqual(self.anonymous.get("/api/sports/profiles/me/avatar").status_code, 401)
        self.assertEqual(
            self.owner.put("/api/sports/profiles/me/avatar", json=jpg_payload, headers={"Origin": "https://other.test"}).status_code,
            403,
        )

    def test_avatar_validation_rejects_bad_images(self):
        self.assertEqual(self.owner.put("/api/sports/profiles/me", json=BASE_PROFILE).status_code, 200)

        bad_inputs = [
            "not-valid-base64!!!",
            to_base64(make_image_bytes("PNG", (256, 256))),
            to_base64(make_image_bytes("JPEG", (128, 128))),
            to_base64(b"\xff\xd8\xffcorrupted-image-data\xff\xd9"),
        ]
        for data in bad_inputs:
            res = self.owner.put("/api/sports/profiles/me/avatar", json={"data": data})
            self.assertEqual(res.status_code, 422)

    def test_contact_details_validation_and_privacy(self):
        hidden_contact = BASE_PROFILE | {
            "contact_email": "player@example.com",
            "contact_phone": "+60 12-345 6789",
            "share_contact": False,
        }
        self.assertEqual(self.owner.put("/api/sports/profiles/me", json=hidden_contact).status_code, 200)
        code = self.owner.get("/api/auth/me").json()["account_code"]

        # Owner sees saved contact info; another student sees empty strings while share_contact is False
        own = self.owner.get("/api/sports/profiles/me").json()["profile"]
        self.assertEqual(own["contact_email"], "player@example.com")
        self.assertEqual(own["contact_phone"], "+60 12-345 6789")
        self.assertFalse(own["share_contact"])

        member_hidden = self.member.get(f"/api/sports/profiles/{code}").json()["profile"]
        self.assertEqual(member_hidden["contact_email"], "")
        self.assertEqual(member_hidden["contact_phone"], "")

        # Turning on share_contact exposes contact info to verified members
        shared_contact = hidden_contact | {"share_contact": True}
        self.assertEqual(self.owner.put("/api/sports/profiles/me", json=shared_contact).status_code, 200)

        member_visible = self.member.get(f"/api/sports/profiles/{code}").json()["profile"]
        self.assertEqual(member_visible["contact_email"], "player@example.com")
        self.assertEqual(member_visible["contact_phone"], "+60 12-345 6789")

        # Invalid contact formats should fail with 422
        for bad in ({"contact_email": "bad-email"}, {"contact_phone": "abc-123"}, {"contact_phone": "123"}):
            res = self.owner.put("/api/sports/profiles/me", json=BASE_PROFILE | bad)
            self.assertEqual(res.status_code, 422)


if __name__ == "__main__":
    unittest.main()
