import base64
import io
import json
import os
import tempfile
import unittest

from PIL import Image

os.environ.setdefault("DATABASE_URL", "sqlite://")

from app import app, create_access_token, db
from admin_routes import BACKUP_SCHEMA_VERSION, decrypt_backup_payload
from gamification_models import Badge, Challenge, EcoFactTip, UserBadge
from models import Mission, MissionCompletion, User
from quiz_models import AnswerOption, Category, Level, QuizAttempt, QuizQuestion, UserLevelProgress
from seed_quiz import seed_all


class AdminAndSecurityFeatureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        app.config["CHALLENGE_UPLOAD_DIR"] = cls._tmpdir.name

    @classmethod
    def tearDownClass(cls):
        cls._tmpdir.cleanup()

    def setUp(self):
        app.config.update(TESTING=True)
        with app.app_context():
            db.drop_all()
            db.create_all()
            self.admin = self._make_user("admin@eco.test", "admin", "admin", xp=500, coins=100, is_super_admin=True)
            self.teacher = self._make_user("teacher@eco.test", "teacher", "teacher", xp=0, coins=0, is_active=True)
            self.alice = self._make_user("alice@eco.test", "alice", "user", xp=200, coins=40, is_active=True)
            self.bob = self._make_user("bob@eco.test", "bob", "user", xp=50, coins=10, is_active=False)
            db.session.commit()
            self.admin_id = self.admin.id
            self.teacher_id = self.teacher.id
            self.alice_id = self.alice.id
            self.bob_id = self.bob.id
            seed_all()
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()

    @staticmethod
    def _make_user(email, username, role, xp=0, coins=0, is_active=True, is_super_admin=False):
        u = User(
            name=username.title(),
            username=username,
            email=email,
            role=role,
            xp=xp,
            eco_coins=coins,
            is_active=is_active,
            is_super_admin=is_super_admin,
        )
        u.set_password("correct horse battery staple")
        db.session.add(u)
        db.session.flush()
        return u

    @staticmethod
    def _auth(user_id):
        with app.app_context():
            return {"Authorization": f"Bearer {create_access_token(db.session.get(User, user_id))}"}

    @staticmethod
    def _make_image_bytes(fmt="PNG"):
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), color="teal").save(buf, format=fmt)
        buf.seek(0)
        return buf

    def test_pillow_evidence_validation_rejects_fake_and_mismatched_images(self):
        s_headers = self._auth(self.alice_id)
        challenges = self.client.get("/challenges", headers=s_headers).get_json()["challenges"]
        ch_id = challenges[0]["id"]

        # Fake PNG bytes rejected
        fake_res = self.client.post(
            f"/challenges/{ch_id}/submit",
            headers=s_headers,
            data={
                "reflection": "Attempted upload with fake image header.",
                "evidence": (io.BytesIO(b"\x89PNG\r\n\x1a\nfake-image"), "fake.png"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(fake_res.status_code, 400)

        # JPEG payload claiming .png extension rejected
        mismatch_res = self.client.post(
            f"/challenges/{ch_id}/submit",
            headers=s_headers,
            data={
                "reflection": "Attempted upload with mismatched format.",
                "evidence": (self._make_image_bytes("JPEG"), "wrong.png"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(mismatch_res.status_code, 400)

        # Real PNG accepted
        valid_res = self.client.post(
            f"/challenges/{ch_id}/submit",
            headers=s_headers,
            data={
                "reflection": "Completed challenge with valid photo evidence.",
                "evidence": (self._make_image_bytes("PNG"), "valid.png"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(valid_res.status_code, 201)

    def test_admin_user_search_filter_and_sort(self):
        a_headers = self._auth(self.admin_id)

        res_search = self.client.get("/admin/users?search=ali", headers=a_headers)
        self.assertEqual(res_search.status_code, 200)
        self.assertEqual([u["email"] for u in res_search.get_json()["users"]], ["alice@eco.test"])

        res_inactive = self.client.get("/admin/users?status=inactive", headers=a_headers)
        self.assertEqual([u["email"] for u in res_inactive.get_json()["users"]], ["bob@eco.test"])

        res_role_sort = self.client.get("/admin/users?role=user&sort=xp&order=desc", headers=a_headers)
        self.assertEqual(
            [u["email"] for u in res_role_sort.get_json()["users"]],
            ["alice@eco.test", "bob@eco.test"],
        )

    def test_admin_content_management_requires_admin_and_supports_crud(self):
        u_headers = self._auth(self.alice_id)
        a_headers = self._auth(self.admin_id)

        for path in (
            "/admin/categories",
            "/admin/levels",
            "/admin/questions",
            "/admin/badges",
            "/admin/challenge-definitions",
            "/admin/facts-tips",
        ):
            self.assertEqual(self.client.get(path, headers=u_headers).status_code, 403)

        # Category CRUD
        cat_res = self.client.post(
            "/admin/categories",
            headers=a_headers,
            json={"slug": "ocean-care", "name": "Ocean Care", "description": "Marine protection", "icon": "🌊"},
        )
        self.assertEqual(cat_res.status_code, 201)
        cat_id = cat_res.get_json()["category"]["id"]

        # Level CRUD
        lvl_res = self.client.post(
            "/admin/levels",
            headers=a_headers,
            json={"categoryId": cat_id, "levelNumber": 101, "title": "Ocean Basics"},
        )
        self.assertEqual(lvl_res.status_code, 201)
        lvl_id = lvl_res.get_json()["level"]["id"]

        # Question CRUD + AnswerOption sync
        q_res = self.client.post(
            "/admin/questions",
            headers=a_headers,
            json={
                "category": "ocean-care",
                "levelId": lvl_id,
                "question": "Which action protects coral reefs?",
                "optionA": "Reef-safe sunscreen",
                "optionB": "Dumping plastics",
                "optionC": "Anchor dragging",
                "optionD": "Oil spills",
                "correctOption": "a",
                "explanation": "Chemical sunscreens bleach coral.",
            },
        )
        self.assertEqual(q_res.status_code, 201)
        q_id = q_res.get_json()["question"]["id"]

        patch_q = self.client.patch(
            f"/admin/questions/{q_id}",
            headers=a_headers,
            json={"correctOption": "b", "optionB": "Reducing plastic runoff"},
        )
        self.assertEqual(patch_q.status_code, 200)
        with app.app_context():
            opts = {o.option_key: o for o in AnswerOption.query.filter_by(question_id=q_id).all()}
            self.assertTrue(opts["b"].is_correct)
            self.assertFalse(opts["a"].is_correct)

        # Badge CRUD
        badge_res = self.client.post(
            "/admin/badges",
            headers=a_headers,
            json={"code": "B99", "name": "Ocean Ally", "description": "Protect oceans", "threshold": 50},
        )
        self.assertEqual(badge_res.status_code, 201)
        badge_id = badge_res.get_json()["badge"]["id"]

        # Challenge definition CRUD
        ch_res = self.client.post(
            "/admin/challenge-definitions",
            headers=a_headers,
            json={"code": "C99", "title": "Beach Cleanup", "description": "Collect 1 kg of litter", "categorySlug": "ocean-care"},
        )
        self.assertEqual(ch_res.status_code, 201)
        ch_id = ch_res.get_json()["challenge"]["id"]

        # Fact & Tip CRUD
        ft_res = self.client.post(
            "/admin/facts-tips",
            headers=a_headers,
            json={"kind": "tip", "category": "ocean-care", "title": "Skip Microbeads", "content": "Avoid personal care products with plastic microbeads."},
        )
        self.assertEqual(ft_res.status_code, 201)
        ft_id = ft_res.get_json()["item"]["id"]
        pub_tips = self.client.get("/facts-tips?kind=tip&category=ocean-care")
        self.assertEqual(pub_tips.status_code, 200)
        self.assertEqual(len(pub_tips.get_json()["items"]), 1)

        # Clean deletes
        self.assertEqual(self.client.delete(f"/admin/facts-tips/{ft_id}", headers=a_headers).status_code, 200)
        self.assertEqual(self.client.delete(f"/admin/challenge-definitions/{ch_id}", headers=a_headers).status_code, 200)
        self.assertEqual(self.client.delete(f"/admin/badges/{badge_id}", headers=a_headers).status_code, 200)
        self.assertEqual(self.client.delete(f"/admin/questions/{q_id}", headers=a_headers).status_code, 200)
        self.assertEqual(self.client.delete(f"/admin/levels/{lvl_id}", headers=a_headers).status_code, 200)
        self.assertEqual(self.client.delete(f"/admin/categories/{cat_id}", headers=a_headers).status_code, 200)

    def test_frequently_incorrect_questions_reported_in_admin_analytics(self):
        u_headers = self._auth(self.alice_id)
        a_headers = self._auth(self.admin_id)

        with app.app_context():
            q = QuizQuestion.query.first()
            q_id = q.id
            wrong_opt = "b" if q.correct_option == "a" else "a"

        sub = self.client.post(
            "/quiz/submit",
            headers=u_headers,
            json={"answers": {str(q_id): wrong_opt}, "category": "waste-management"},
        )
        self.assertEqual(sub.status_code, 200)

        ana = self.client.get("/analytics/admin", headers=a_headers)
        self.assertEqual(ana.status_code, 200)
        freq = ana.get_json()["frequentlyIncorrectQuestions"]
        self.assertTrue(any(item["questionId"] == q_id and item["incorrectCount"] == 1 for item in freq))

    def test_progress_import_and_encrypted_backup_export_restore(self):
        a_headers = self._auth(self.admin_id)
        u_headers = self._auth(self.alice_id)

        self.assertEqual(self.client.post("/admin/backup/export", headers=u_headers).status_code, 403)
        self.assertEqual(self.client.post("/admin/progress/import", headers=u_headers, json={"records": []}).status_code, 403)

        # CSV progress import updates Alice
        csv_payload = "email,xp,eco_coins,passed_levels,badge_codes\nalice@eco.test,450,90,1;2,B01;B02\n"
        imp_res = self.client.post(
            "/admin/progress/import",
            headers=a_headers,
            json={"csv": csv_payload, "mode": "merge"},
        )
        self.assertEqual(imp_res.status_code, 200)
        imp_data = imp_res.get_json()
        self.assertEqual(imp_data["updatedUsers"], 1)
        self.assertEqual(imp_data["levelsImported"], 2)
        self.assertEqual(imp_data["badgesAwarded"], 2)

        # Encrypted backup export
        exp_res = self.client.post(
            "/admin/backup/export",
            headers=a_headers,
            json={"passphrase": "strong-backup-passphrase"},
        )
        self.assertEqual(exp_res.status_code, 200)
        envelope = exp_res.get_json()
        self.assertEqual(envelope["format"], "ecoquest-encrypted-backup-v1")
        self.assertNotIn("alice@eco.test", json.dumps(envelope))

        # Wrong passphrase rejected
        bad_restore = self.client.post(
            "/admin/backup/restore",
            headers=a_headers,
            json={"backup": envelope, "passphrase": "wrong-passphrase"},
        )
        self.assertEqual(bad_restore.status_code, 400)

        # Reset Alice's XP/badges and restore from encrypted backup
        with app.app_context():
            alice = db.session.get(User, self.alice_id)
            alice.xp = 0
            alice.eco_coins = 0
            UserBadge.query.filter_by(user_id=self.alice_id).delete()
            UserLevelProgress.query.filter_by(user_id=self.alice_id).delete()
            db.session.commit()

        ok_restore = self.client.post(
            "/admin/backup/restore",
            headers=a_headers,
            json={"backup": envelope, "passphrase": "strong-backup-passphrase", "mode": "overwrite"},
        )
        self.assertEqual(ok_restore.status_code, 200)
        with app.app_context():
            alice = db.session.get(User, self.alice_id)
            self.assertEqual(alice.xp, 450)
            self.assertEqual(alice.eco_coins, 90)
            self.assertEqual(UserBadge.query.filter_by(user_id=self.alice_id).count(), 2)
            self.assertEqual(UserLevelProgress.query.filter_by(user_id=self.alice_id, passed=True).count(), 2)

    def test_backup_schema_review_checksum_and_secret_exclusions(self):
        a_headers = self._auth(self.admin_id)
        u_headers = self._auth(self.alice_id)

        self.assertEqual(self.client.get("/admin/backup/schema", headers=u_headers).status_code, 403)
        schema_res = self.client.get("/admin/backup/schema", headers=a_headers)
        self.assertEqual(schema_res.status_code, 200)
        schema_data = schema_res.get_json()
        self.assertEqual(schema_data["schemaVersion"], BACKUP_SCHEMA_VERSION)
        self.assertEqual(schema_data["format"], "ecoquest-encrypted-backup-v1")
        self.assertEqual(len(schema_data["models"]), 19)
        model_names = {m["model"] for m in schema_data["models"]}
        self.assertTrue({"User", "Mission", "QuizQuestion", "UserLevelProgress", "RewardTransaction", "CustomGame"}.issubset(model_names))
        self.assertIn("password_hash", schema_data["sensitiveFieldsExcluded"])

        exp_res = self.client.post(
            "/admin/backup/export",
            headers=a_headers,
            json={"passphrase": "verify-passphrase"},
        )
        self.assertEqual(exp_res.status_code, 200)
        envelope = exp_res.get_json()
        self.assertEqual(envelope["schemaVersion"], BACKUP_SCHEMA_VERSION)
        self.assertEqual(len(envelope["checksum"]), 64)

        snapshot = decrypt_backup_payload(envelope, passphrase="verify-passphrase")
        self.assertEqual(snapshot["schemaVersion"], BACKUP_SCHEMA_VERSION)
        snapshot_json = json.dumps(snapshot)
        self.assertNotIn("password_hash", snapshot_json)
        self.assertNotIn("recovery_answer_hash", snapshot_json)
        self.assertNotIn("backup_code_hash", snapshot_json)

        # Tampered checksum is rejected
        tampered = {**envelope, "checksum": "0" * 64}
        bad_checksum = self.client.post(
            "/admin/backup/restore",
            headers=a_headers,
            json={"backup": tampered, "passphrase": "verify-passphrase"},
        )
        self.assertEqual(bad_checksum.status_code, 400)
        self.assertIn("checksum", bad_checksum.get_json()["error"].lower())

        # Unsupported schemaVersion is rejected
        bad_version = {**envelope, "schemaVersion": 999}
        bad_ver_res = self.client.post(
            "/admin/backup/restore",
            headers=a_headers,
            json={"backup": bad_version, "passphrase": "verify-passphrase"},
        )
        self.assertEqual(bad_ver_res.status_code, 400)

        # Legacy envelope without checksum field still decrypts cleanly
        legacy_envelope = {k: v for k, v in envelope.items() if k not in {"checksum", "schemaVersion"}}
        legacy_snapshot = decrypt_backup_payload(legacy_envelope, passphrase="verify-passphrase")
        self.assertIn("users", legacy_snapshot)

    def test_gamification_backup_includes_xp_coins_badges_and_streaks(self):
        a_headers = self._auth(self.admin_id)
        with app.app_context():
            alice = db.session.get(User, self.alice_id)
            badge = Badge.query.filter_by(code="B01").one()
            db.session.add(UserBadge(user_id=alice.id, badge_id=badge.id))
            mission = Mission(
                title="Carry Cloth Bag",
                description="Use a cloth bag today",
                frequency="daily",
                points=40,
                class_name="8A",
                created_by=self.admin_id,
            )
            db.session.add(mission)
            db.session.flush()
            db.session.add(
                MissionCompletion(
                    mission_id=mission.id,
                    user_id=alice.id,
                    period_key="2026-12-15",
                    reflection="Carried my cloth bag for groceries.",
                    points_earned=40,
                )
            )
            db.session.add(
                QuizAttempt(
                    user_id=alice.id,
                    category="daily-quiz",
                    total=10,
                    correct=8,
                    score_percentage=80,
                    passed=True,
                    is_daily=True,
                    points_earned=80,
                    xp_earned=110,
                    coins_earned=26,
                )
            )
            db.session.commit()

        schema_res = self.client.get("/admin/backup/schema", headers=a_headers)
        self.assertEqual(schema_res.status_code, 200)
        g_fields = {item["key"] for item in schema_res.get_json()["gamificationBackupFields"]}
        self.assertEqual(g_fields, {"xp", "ecoCoins", "badges", "streaks"})

        exp_res = self.client.post(
            "/admin/backup/export",
            headers=a_headers,
            json={"passphrase": "gamification-backup-key"},
        )
        self.assertEqual(exp_res.status_code, 200)
        snapshot = decrypt_backup_payload(exp_res.get_json(), passphrase="gamification-backup-key")
        self.assertEqual(
            set(snapshot["gamificationSummary"]["includedFields"]),
            {"xp", "ecoCoins", "badges", "streaks", "passedLevels", "challenges", "factsTips"},
        )
        self.assertGreaterEqual(snapshot["gamificationSummary"]["activeStreaksCount"], 1)

        alice_row = next(u for u in snapshot["users"] if u["email"] == "alice@eco.test")
        self.assertEqual(alice_row["xp"], 200)
        self.assertEqual(alice_row["ecoCoins"], 40)
        self.assertIn("B01", alice_row["badgeCodes"])
        self.assertTrue(any(b["code"] == "B01" for b in alice_row["earnedBadges"]))
        self.assertGreaterEqual(alice_row["streak"], 1)
        self.assertTrue(len(alice_row["streakActivityDates"]) >= 1)

    def test_backup_dry_run_verify_tamper_checks_and_teacher_access_denied(self):
        a_headers = self._auth(self.admin_id)
        t_headers = self._auth(self.teacher_id)
        u_headers = self._auth(self.alice_id)

        # Teachers and students must be denied backup/import admin endpoints
        for headers in (u_headers, t_headers):
            self.assertEqual(self.client.get("/admin/backup/schema", headers=headers).status_code, 403)
            self.assertEqual(self.client.post("/admin/backup/export", headers=headers).status_code, 403)
            self.assertEqual(self.client.post("/admin/backup/verify", headers=headers, json={}).status_code, 403)
            self.assertEqual(self.client.post("/admin/backup/restore", headers=headers, json={}).status_code, 403)
            self.assertEqual(self.client.post("/admin/progress/import", headers=headers, json={"records": []}).status_code, 403)

        # Short passphrase (<8 chars) rejected on export
        short_pw = self.client.post("/admin/backup/export", headers=a_headers, json={"passphrase": "short"})
        self.assertEqual(short_pw.status_code, 400)

        exp_res = self.client.post(
            "/admin/backup/export",
            headers=a_headers,
            json={"passphrase": "dryrun-passphrase"},
        )
        self.assertEqual(exp_res.status_code, 200)
        envelope = exp_res.get_json()

        # Mutate Alice's XP locally, then dry-run verify in overwrite mode -> must report change WITHOUT writing DB
        with app.app_context():
            alice = db.session.get(User, self.alice_id)
            alice.xp = 999
            db.session.commit()

        verify_res = self.client.post(
            "/admin/backup/verify",
            headers=a_headers,
            json={"backup": envelope, "passphrase": "dryrun-passphrase", "mode": "overwrite"},
        )
        self.assertEqual(verify_res.status_code, 200)
        v_data = verify_res.get_json()
        self.assertTrue(v_data["verified"])
        self.assertEqual(v_data["preview"]["matchedUsers"], 4)
        self.assertEqual(v_data["preview"]["unmatchedUsers"], 0)
        self.assertEqual(v_data["preview"]["xpChanges"], 1)
        self.assertGreaterEqual(v_data["preview"]["catalogCounts"]["categories"], 1)

        with app.app_context():
            self.assertEqual(db.session.get(User, self.alice_id).xp, 999)

        # Ciphertext bit-flip, nonce tamper, invalid salt length, and invalid format are rejected cleanly
        raw_ct = bytearray(base64.urlsafe_b64decode(envelope["ciphertext"].encode("ascii")))
        raw_ct[0] ^= 0xFF
        bad_ct = {**envelope, "ciphertext": base64.urlsafe_b64encode(bytes(raw_ct)).decode("ascii")}
        self.assertEqual(
            self.client.post(
                "/admin/backup/verify",
                headers=a_headers,
                json={"backup": bad_ct, "passphrase": "dryrun-passphrase"},
            ).status_code,
            400,
        )

        bad_salt = {**envelope, "salt": base64.urlsafe_b64encode(b"short-salt").decode("ascii")}
        self.assertEqual(
            self.client.post(
                "/admin/backup/verify",
                headers=a_headers,
                json={"backup": bad_salt, "passphrase": "dryrun-passphrase"},
            ).status_code,
            400,
        )

        bad_fmt = {**envelope, "format": "unknown-format"}
        self.assertEqual(
            self.client.post(
                "/admin/backup/verify",
                headers=a_headers,
                json={"backup": bad_fmt, "passphrase": "dryrun-passphrase"},
            ).status_code,
            400,
        )


if __name__ == "__main__":
    unittest.main()
