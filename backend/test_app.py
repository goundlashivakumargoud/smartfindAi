"""
End-to-end automated test suite for SmartFind AI backend and multi-agent pipeline.
Tests registration, login, lost & found submission, image upload validation,
search/filtering, privacy stripping, AI matching, ownership verification,
notifications, recovery updates, and admin dashboard moderation.
"""
import io
import os
import tempfile
import unittest
from PIL import Image

# Point test suite to a temporary isolated SQLite database
TEST_DB_FD, TEST_DB_PATH = tempfile.mkstemp(suffix=".db")
os.close(TEST_DB_FD)

import config
config.Config.DATABASE_PATH = TEST_DB_PATH

from app import app
from database import init_db, get_db_connection
from database.seed import seed_database
from app import coordinator


def make_test_png(color=(30, 80, 200)) -> io.BytesIO:
    buf = io.BytesIO()
    img = Image.new("RGB", (120, 120), color)
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


class SmartFindAITestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        conn = get_db_connection()
        try:
            seed_database(conn, coordinator)
        finally:
            conn.close()
        cls.client = app.test_client()

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(TEST_DB_PATH):
            try:
                os.remove(TEST_DB_PATH)
            except OSError:
                pass

    def _auth_header(self, token):
        return {"Authorization": f"Bearer {token}"}

    def test_01_register_and_login(self):
        # Register new student
        res = self.client.post(
            "/api/auth/register",
            json={"name": "Jordan Lee", "email": "jordan@smartfind.edu", "password": "Password123"},
        )
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertIn("token", data)
        self.assertEqual(data["user"]["role"], "student")

        # Login with same user
        res2 = self.client.post(
            "/api/auth/login",
            json={"email": "jordan@smartfind.edu", "password": "Password123"},
        )
        self.assertEqual(res2.status_code, 200)
        self.assertIn("token", res2.get_json())

    def test_02_image_upload_validation(self):
        # Invalid extension should be rejected
        res_bad_ext = self.client.post(
            "/api/lost-items",
            data={
                "item_name": "Bad File Test",
                "category": "Electronics",
                "description": "Testing invalid extension",
                "lost_date": "2026-12-09",
                "lost_location": "Library",
                "contact_email": "jordan@smartfind.edu",
                "image": (io.BytesIO(b"hello"), "script.txt"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(res_bad_ext.status_code, 400)

        # Fake PNG (corrupt image content) should be rejected by Pillow verify
        res_fake_png = self.client.post(
            "/api/lost-items",
            data={
                "item_name": "Fake PNG Test",
                "category": "Electronics",
                "description": "Testing fake PNG content",
                "lost_date": "2026-12-09",
                "lost_location": "Library",
                "contact_email": "jordan@smartfind.edu",
                "image": (io.BytesIO(b"not-a-real-image"), "fake.png"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(res_fake_png.status_code, 400)

    def test_03_lost_found_submission_matching_and_privacy(self):
        # Login Alex and Priya
        alex_token = self.client.post(
            "/api/auth/login", json={"email": "alex@smartfind.edu", "password": "Student@123"}
        ).get_json()["token"]
        priya_token = self.client.post(
            "/api/auth/login", json={"email": "priya@smartfind.edu", "password": "Student@123"}
        ).get_json()["token"]

        # Submit Lost MacBook Charger by Alex
        res_lost = self.client.post(
            "/api/lost-items",
            headers=self._auth_header(alex_token),
            data={
                "item_name": "Apple USB-C MacBook Charger",
                "category": "Electronics",
                "description": "White 67W Apple laptop charger with braided USB-C cable and blue tape mark.",
                "lost_date": "2026-12-09",
                "lost_location": "Engineering Block",
                "contact_email": "alex@smartfind.edu",
                "image": (make_test_png((245, 245, 248)), "charger_lost.png"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(res_lost.status_code, 201)
        lost_id = res_lost.get_json()["item"]["id"]

        # Submit Matching Found MacBook Charger by Priya
        res_found = self.client.post(
            "/api/found-items",
            headers=self._auth_header(priya_token),
            data={
                "item_name": "White Apple Laptop Charger",
                "category": "Electronics",
                "description": "Found white Apple USB-C power adapter with braided cable near lab desk.",
                "found_date": "2026-12-09",
                "found_location": "CS & Engineering Building",
                "finder_contact": "priya-secret@smartfind.edu",
                "image": (make_test_png((242, 242, 246)), "charger_found.png"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(res_found.status_code, 201)
        self.assertGreaterEqual(res_found.get_json()["matches_found"], 1)

        # Public browse & search must NOT expose private emails/contact info
        res_browse = self.client.get("/api/items?q=Charger&type=found&category=Electronics")
        self.assertEqual(res_browse.status_code, 200)
        items = res_browse.get_json()["items"]
        self.assertGreaterEqual(len(items), 1)
        for it in items:
            self.assertNotIn("finder_contact", it)
            self.assertNotIn("contact_email", it)
            self.assertNotIn("contact_detail", it)

        # Verify AI Matches list contains our match
        res_matches = self.client.get("/api/matches")
        self.assertEqual(res_matches.status_code, 200)
        matches = res_matches.get_json()["matches"]
        target_match = next(
            (m for m in matches if m["lost_item"]["id"] == lost_id), None
        )
        self.assertIsNotNone(target_match)
        self.assertGreater(target_match["confidence_score"], 50.0)

        # Ownership verification: get questions, submit claim (with PIN redaction check)
        match_id = target_match["id"]
        q_res = self.client.get(f"/api/matches/{match_id}/questions")
        self.assertEqual(q_res.status_code, 200)
        questions = q_res.get_json()["questions"]
        self.assertGreaterEqual(len(questions), 3)

        claim_res = self.client.post(
            "/api/claims",
            headers=self._auth_header(alex_token),
            json={
                "match_id": match_id,
                "answers": [
                    {"id": questions[0]["id"], "answer": "Apple 67W white charger pin: 9999"},
                    {"id": questions[1]["id"], "answer": "Has blue tape wrapped near the plug"},
                ],
            },
        )
        self.assertEqual(claim_res.status_code, 201)
        claim_data = claim_res.get_json()
        self.assertTrue(claim_data["sensitive_redacted"])
        claim_id = claim_data["claim_id"]

        # Claimant cannot approve their own claim
        self_approve = self.client.post(
            f"/api/claims/{claim_id}/review",
            headers=self._auth_header(alex_token),
            json={"decision": "approved"},
        )
        self.assertEqual(self_approve.status_code, 403)

        # Finder (Priya) approves claim
        approve_res = self.client.post(
            f"/api/claims/{claim_id}/review",
            headers=self._auth_header(priya_token),
            json={"decision": "approved", "handover_notes": "Library Front Desk"},
        )
        self.assertEqual(approve_res.status_code, 200)

        # Check notifications for Alex
        notif_res = self.client.get("/api/notifications", headers=self._auth_header(alex_token))
        self.assertEqual(notif_res.status_code, 200)
        self.assertGreaterEqual(len(notif_res.get_json()["notifications"]), 1)

        # Complete recovery record
        claims_res = self.client.get("/api/claims", headers=self._auth_header(alex_token))
        target_claim = next(c for c in claims_res.get_json()["claims"] if c["id"] == claim_id)
        recovery_id = target_claim["recovery"]["id"]
        rec_res = self.client.post(
            f"/api/recoveries/{recovery_id}/status",
            headers=self._auth_header(alex_token),
            json={"status": "completed"},
        )
        self.assertEqual(rec_res.status_code, 200)

    def test_04_admin_dashboard_and_moderation(self):
        admin_token = self.client.post(
            "/api/auth/login", json={"email": "admin@smartfind.edu", "password": "Admin@123"}
        ).get_json()["token"]

        ov_res = self.client.get("/api/admin/overview", headers=self._auth_header(admin_token))
        self.assertEqual(ov_res.status_code, 200)
        stats = ov_res.get_json()["stats"]
        self.assertGreaterEqual(stats["total_lost"], 3)
        self.assertGreaterEqual(stats["returned_items"], 1)

        # Publish announcement
        ann_res = self.client.post(
            "/api/admin/announcements",
            headers=self._auth_header(admin_token),
            json={"title": "Test Notice", "message": "Lost & Found desk open 9-5."},
        )
        self.assertEqual(ann_res.status_code, 201)

        # Create spam lost report and remove it via admin endpoint
        spam_res = self.client.post(
            "/api/lost-items",
            json={
                "item_name": "Spam Report",
                "category": "Other",
                "description": "Inappropriate spam entry",
                "lost_date": "2026-12-09",
                "lost_location": "Campus",
                "contact_email": "spam@smartfind.edu",
            },
        )
        spam_id = spam_res.get_json()["item"]["id"]
        del_res = self.client.delete(
            f"/api/admin/items/lost/{spam_id}",
            headers=self._auth_header(admin_token),
        )
        self.assertEqual(del_res.status_code, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
