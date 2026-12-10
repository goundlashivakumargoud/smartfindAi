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
config.Config.DATABASE_URL = f"sqlite:///{TEST_DB_PATH}"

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
        # Delete spam report
        del_res = self.client.delete(
            f"/api/admin/items/lost/{spam_id}",
            headers=self._auth_header(admin_token),
        )
        self.assertEqual(del_res.status_code, 200)

    def test_05_ai_image_recognition_and_duplicate_detection(self):
        # 1. Live AI image recognition endpoint
        ai_res = self.client.post(
            "/api/ai/analyze-image",
            data={"image": (make_test_png((20, 60, 180)), "blue_item.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(ai_res.status_code, 200)
        ai_data = ai_res.get_json()
        self.assertIn("dominant_colors", ai_data)
        self.assertIn("suggested_category", ai_data)

        # 2. Duplicate report detection against existing seeded lost item
        dup_res = self.client.post(
            "/api/lost-items",
            data={
                "item_name": "Sony WH-1000XM5 Wireless Headphones",
                "category": "Electronics",
                "description": "Midnight navy blue over-ear headphones lost near library.",
                "lost_date": "2026-12-08",
                "lost_location": "Central Library 2nd Floor",
                "contact_email": "alex@smartfind.edu",
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(dup_res.status_code, 409)
        self.assertTrue(dup_res.get_json()["duplicate_detected"])

        # 3. Force submit bypasses duplicate warning cleanly
        force_res = self.client.post(
            "/api/lost-items",
            data={
                "item_name": "Sony WH-1000XM5 Wireless Headphones",
                "category": "Electronics",
                "description": "Second pair lost by another student.",
                "lost_date": "2026-12-08",
                "lost_location": "Central Library 2nd Floor",
                "contact_email": "alex@smartfind.edu",
                "force_submit": "true",
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(force_res.status_code, 201)

    def test_06_college_email_verification_and_email_logs(self):
        reg_res = self.client.post(
            "/api/auth/register",
            json={"name": "Meera Nair", "email": "meera@college.edu", "password": "Password123"},
        )
        self.assertEqual(reg_res.status_code, 201)
        reg_data = reg_res.get_json()
        self.assertFalse(reg_data["user"]["is_verified"])
        self.assertTrue(reg_data["college_domain_valid"])
        code = reg_data.get("dev_verification_code")
        self.assertTrue(code)
        token = reg_data["token"]

        # Verify with code
        ver_res = self.client.post(
            "/api/auth/verify-email",
            headers=self._auth_header(token),
            json={"code": code},
        )
        self.assertEqual(ver_res.status_code, 200)
        self.assertTrue(ver_res.get_json()["user"]["is_verified"])

        # Email log recorded
        logs_res = self.client.get("/api/email-logs", headers=self._auth_header(token))
        self.assertEqual(logs_res.status_code, 200)
        self.assertGreaterEqual(len(logs_res.get_json()["email_logs"]), 1)

    def test_07_qr_recovery_campus_map_analytics_and_chatbot(self):
        admin_token = self.client.post(
            "/api/auth/login", json={"email": "admin@smartfind.edu", "password": "Admin@123"}
        ).get_json()["token"]
        alex_token = self.client.post(
            "/api/auth/login", json={"email": "alex@smartfind.edu", "password": "Student@123"}
        ).get_json()["token"]

        # Find an existing match and approve a claim to test QR generation + verification
        matches = self.client.get("/api/matches").get_json()["matches"]
        match_id = matches[0]["id"]
        q_res = self.client.get(f"/api/matches/{match_id}/questions").get_json()["questions"]
        claim_res = self.client.post(
            "/api/claims",
            headers=self._auth_header(alex_token),
            json={"match_id": match_id, "answers": [{"id": q_res[0]["id"], "answer": "Midnight blue Sony headphones"}]},
        )
        self.assertEqual(claim_res.status_code, 201)
        claim_id = claim_res.get_json()["claim_id"]

        app_res = self.client.post(
            f"/api/claims/{claim_id}/review",
            headers=self._auth_header(admin_token),
            json={"decision": "approved"},
        )
        self.assertEqual(app_res.status_code, 200)

        claims = self.client.get("/api/claims", headers=self._auth_header(alex_token)).get_json()["claims"]
        rec = next(c["recovery"] for c in claims if c["id"] == claim_id)
        self.assertTrue(rec["recovery_code"].startswith("SF-REC-"))

        # Fetch QR code PNG
        qr_res = self.client.get(
            f"/api/recoveries/{rec['id']}/qr",
            headers=self._auth_header(alex_token),
        )
        self.assertEqual(qr_res.status_code, 200)
        self.assertEqual(qr_res.content_type, "image/png")

        # Admin verifies QR code
        vqr_res = self.client.post(
            "/api/recoveries/verify-qr",
            headers=self._auth_header(admin_token),
            json={"recovery_code": rec["recovery_code"]},
        )
        self.assertEqual(vqr_res.status_code, 200)

        # Campus buildings, Analytics, and Multilingual Chatbot
        b_res = self.client.get("/api/campus/buildings")
        self.assertEqual(b_res.status_code, 200)
        self.assertGreaterEqual(len(b_res.get_json()["buildings"]), 8)

        an_res = self.client.get("/api/analytics")
        self.assertEqual(an_res.status_code, 200)
        self.assertIn("by_category", an_res.get_json())

        for lang in ("en", "te", "hi"):
            chat_res = self.client.post("/api/chatbot", json={"message": "Find headphones", "language": lang})
            self.assertEqual(chat_res.status_code, 200)
            self.assertTrue(chat_res.get_json()["reply"])

        sup_res = self.client.post(
            "/api/support",
            headers=self._auth_header(alex_token),
            json={"topic": "Campus Desk Pickup", "message": "Is the desk open Saturday?"},
        )
        self.assertEqual(sup_res.status_code, 201)

    def test_08_rbac_security_audit_logs_and_backup(self):
        admin_token = self.client.post(
            "/api/auth/login", json={"email": "admin@smartfind.edu", "password": "Admin@123"}
        ).get_json()["token"]
        staff_token = self.client.post(
            "/api/auth/login", json={"email": "staff@smartfind.edu", "password": "Staff@123"}
        ).get_json()["token"]
        alex_token = self.client.post(
            "/api/auth/login", json={"email": "alex@smartfind.edu", "password": "Student@123"}
        ).get_json()["token"]

        # Security headers check
        health = self.client.get("/api/health")
        self.assertEqual(health.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(health.headers.get("X-Frame-Options"), "SAMEORIGIN")

        # Student & Staff cannot access admin-only user list
        self.assertEqual(self.client.get("/api/admin/users", headers=self._auth_header(alex_token)).status_code, 403)
        self.assertEqual(self.client.get("/api/admin/users", headers=self._auth_header(staff_token)).status_code, 403)

        # Staff CAN access /api/claims queue
        self.assertEqual(self.client.get("/api/claims", headers=self._auth_header(staff_token)).status_code, 200)

        # Admin can inspect users, audit logs, and download safe backup (no password hashes!)
        users_res = self.client.get("/api/admin/users", headers=self._auth_header(admin_token))
        self.assertEqual(users_res.status_code, 200)
        for u in users_res.get_json()["users"]:
            self.assertNotIn("password_hash", u)

        audit_res = self.client.get("/api/admin/audit-logs", headers=self._auth_header(admin_token))
        self.assertEqual(audit_res.status_code, 200)
        self.assertGreaterEqual(len(audit_res.get_json()["audit_logs"]), 1)

        backup_res = self.client.get("/api/admin/backup", headers=self._auth_header(admin_token))
        self.assertEqual(backup_res.status_code, 200)
        backup_json = backup_res.get_json()
        self.assertIn("tables", backup_json)
        for u in backup_json["tables"]["users"]:
            self.assertNotIn("password_hash", u)

        # Privacy export for student
        priv_res = self.client.get("/api/privacy/export", headers=self._auth_header(alex_token))
        self.assertEqual(priv_res.status_code, 200)
        self.assertEqual(priv_res.get_json()["user"]["email"], "alex@smartfind.edu")

    def test_09_trust_spam_detection_nlp_search_and_preferences(self):
        admin_token = self.client.post(
            "/api/auth/login", json={"email": "admin@smartfind.edu", "password": "Admin@123"}
        ).get_json()["token"]
        alex_token = self.client.post(
            "/api/auth/login", json={"email": "alex@smartfind.edu", "password": "Student@123"}
        ).get_json()["token"]

        # 1. Trust & Spam Detection flags suspicious link/scam report
        spam_res = self.client.post(
            "/api/lost-items",
            json={
                "item_name": "URGENT CLICK",
                "category": "Other",
                "description": "Visit http://scam.example.com and send money via crypto telegram!",
                "lost_date": "2026-12-09",
                "lost_location": "Campus",
                "contact_email": "alex@smartfind.edu",
            },
        )
        self.assertEqual(spam_res.status_code, 201)
        spam_item = spam_res.get_json()["item"]
        self.assertTrue(spam_item["is_suspicious"])
        self.assertLess(spam_item["trust_score"], 65.0)

        # Admin clears suspicious flag or removes it
        trust_res = self.client.post(
            f"/api/admin/items/lost/{spam_item['id']}/trust",
            headers=self._auth_header(admin_token),
        )
        self.assertEqual(trust_res.status_code, 200)
        self.client.delete(
            f"/api/admin/items/lost/{spam_item['id']}",
            headers=self._auth_header(admin_token),
        )

        # 2. Natural-language search query
        nl_res = self.client.get("/api/items?q=headphones%20near%20library")
        self.assertEqual(nl_res.status_code, 200)
        self.assertGreaterEqual(len(nl_res.get_json()["items"]), 1)

        # 3. Notification preferences update
        pref_put = self.client.put(
            "/api/notifications/preferences",
            headers=self._auth_header(alex_token),
            json={"in_app_enabled": True, "email_enabled": False, "reminder_enabled": True},
        )
        self.assertEqual(pref_put.status_code, 200)
        self.assertFalse(pref_put.get_json()["preferences"]["email_enabled"])

    def test_10_task_retries_unclaimed_reminders_and_match_review(self):
        from app import task_runner
        admin_token = self.client.post(
            "/api/auth/login", json={"email": "admin@smartfind.edu", "password": "Admin@123"}
        ).get_json()["token"]
        staff_token = self.client.post(
            "/api/auth/login", json={"email": "staff@smartfind.edu", "password": "Staff@123"}
        ).get_json()["token"]

        # 1. Task retry safety check
        with get_db_connection() as conn:
            tid = task_runner.enqueue(conn, "simulate_fail_test", {}, max_attempts=2)
            conn.commit()
            res1 = task_runner.process_pending(conn, coordinator)
            row1 = next(r for r in res1 if r["id"] == tid)
            self.assertEqual(row1["status"], "retrying")
            res2 = task_runner.process_pending(conn, coordinator)
            row2 = next(r for r in res2 if r["id"] == tid)
            self.assertEqual(row2["status"], "failed")

        # 2. Create an older open report & trigger unclaimed reminder sweep
        old_res = self.client.post(
            "/api/lost-items",
            headers=self._auth_header(staff_token),
            json={
                "item_name": "Old Umbrella",
                "category": "Other",
                "description": "Black compact umbrella left in seminar hall.",
                "lost_date": "2026-11-01",
                "lost_location": "Main Auditorium",
                "contact_email": "staff@smartfind.edu",
            },
        )
        self.assertEqual(old_res.status_code, 201)

        run_res = self.client.post(
            "/api/admin/tasks/run",
            headers=self._auth_header(admin_token),
            json={"include_reminders": True, "days_threshold": 7},
        )
        self.assertEqual(run_res.status_code, 200)

        # 3. Staff reviews a candidate match
        matches = self.client.get("/api/matches").get_json()["matches"]
        if matches:
            rev_res = self.client.post(
                f"/api/matches/{matches[0]['id']}/review",
                headers=self._auth_header(staff_token),
                json={"decision": "confirmed", "note": "Verified visually by staff"},
            )
            self.assertEqual(rev_res.status_code, 200)

    def test_11_rate_limiting_and_performance(self):
        import time
        from security import rate_limiter

        rate_limiter.reset()
        # Trigger auth login rate limit (>25 requests)
        last_status = 200
        for _ in range(28):
            r = self.client.post("/api/auth/login", json={"email": "nobody@smartfind.edu", "password": "wrong"})
            last_status = r.status_code
        self.assertEqual(last_status, 429)
        rate_limiter.reset()

        # Performance check on analytics and scan
        t0 = time.perf_counter()
        an = self.client.get("/api/analytics")
        dt = time.perf_counter() - t0
        self.assertEqual(an.status_code, 200)
        self.assertLess(dt, 1.5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
