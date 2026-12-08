import os
import io
import tempfile
import unittest
import zipfile

from PIL import Image

os.environ.setdefault("DATABASE_URL", "sqlite://")

from app import app, create_access_token, db
from gamification_models import ChallengeSubmission, RewardTransaction, UserBadge
from models import AuthSession, User
from quiz_models import AnswerOption, Level, QuizQuestion, UserLevelProgress
from seed_quiz import seed_all


class Form3AFeatureTests(unittest.TestCase):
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
            self.admin = self._create_user("admin@eco.test", "admin", "admin", is_super_admin=True)
            self.student1 = self._create_user("s1@eco.test", "student1", "user")
            self.student2 = self._create_user("s2@eco.test", "student2", "user")
            db.session.commit()
            self.admin_id = self.admin.id
            self.s1_id = self.student1.id
            self.s2_id = self.student2.id
            self.seed_summary = seed_all()
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()

    @staticmethod
    def _create_user(email, username, role, is_super_admin=False):
        u = User(
            name=username.title(),
            username=username,
            email=email,
            role=role,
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

    def test_seed_creates_10_categories_100_levels_and_over_1000_questions(self):
        self.assertEqual(self.seed_summary["categories"], 10)
        self.assertEqual(self.seed_summary["levels"], 100)
        self.assertGreaterEqual(self.seed_summary["questions_total"], 1000)
        self.assertGreaterEqual(self.seed_summary["badges"], 30)
        self.assertGreaterEqual(self.seed_summary["challenges"], 50)
        with app.app_context():
            sample_q = QuizQuestion.query.first()
            self.assertEqual(AnswerOption.query.filter_by(question_id=sample_q.id).count(), 4)

    def test_recovery_question_and_single_use_backup_code_reset(self):
        setup_res = self.client.post(
            "/auth/recovery/setup",
            headers=self._auth(self.s1_id),
            json={"recoveryQuestion": "First school name?", "recoveryAnswer": "Green Valley"},
        )
        self.assertEqual(setup_res.status_code, 200)
        backup_code = setup_res.get_json()["backupCode"]

        q_res = self.client.post("/auth/recovery/question", json={"email": "s1@eco.test"})
        self.assertEqual(q_res.status_code, 200)
        self.assertEqual(q_res.get_json()["recoveryQuestion"], "First school name?")

        # Sign in once to verify session revocation after password reset
        self.client.post(
            "/signin",
            headers={"Origin": "http://localhost:5173"},
            json={"email": "s1@eco.test", "password": "correct horse battery staple"},
        )

        reset_res = self.client.post(
            "/auth/recovery/reset",
            json={
                "email": "s1@eco.test",
                "recoveryAnswer": "  green   valley ",
                "newPassword": "new secure password 1",
            },
        )
        self.assertEqual(reset_res.status_code, 200)
        with app.app_context():
            self.assertEqual(AuthSession.query.filter_by(user_id=self.s1_id, revoked_at=None).count(), 0)

        # Backup code works once, then fails on replay
        code_reset = self.client.post(
            "/auth/recovery/reset",
            json={
                "email": "s1@eco.test",
                "backupCode": backup_code,
                "newPassword": "new secure password 2",
            },
        )
        self.assertEqual(code_reset.status_code, 200)

        replay = self.client.post(
            "/auth/recovery/reset",
            json={
                "email": "s1@eco.test",
                "backupCode": backup_code,
                "newPassword": "new secure password 3",
            },
        )
        self.assertEqual(replay.status_code, 401)

    def test_level_unlock_progression_and_mid_quiz_resume(self):
        headers = self._auth(self.s1_id)
        levels_res = self.client.get("/quiz/levels", headers=headers)
        self.assertEqual(levels_res.status_code, 200)
        levels = levels_res.get_json()["levels"]
        self.assertEqual(len(levels), 100)
        self.assertTrue(levels[0]["unlocked"])
        self.assertFalse(levels[1]["unlocked"])

        # Locked level 2 cannot start
        locked_start = self.client.post(f"/quiz/levels/{levels[1]['id']}/start", headers=headers)
        self.assertEqual(locked_start.status_code, 403)

        # Start level 1, save progress at index 2, and resume
        start_res = self.client.post(f"/quiz/levels/{levels[0]['id']}/start", headers=headers)
        self.assertEqual(start_res.status_code, 201)
        session_id = start_res.get_json()["sessionId"]
        questions = start_res.get_json()["questions"]

        patch_res = self.client.patch(
            f"/quiz/sessions/{session_id}",
            headers=headers,
            json={"currentIndex": 2, "answers": {str(questions[0]["id"]): "a"}},
        )
        self.assertEqual(patch_res.status_code, 200)

        active_res = self.client.get("/quiz/sessions/active", headers=headers)
        self.assertEqual(active_res.status_code, 200)
        self.assertEqual(active_res.get_json()["session"]["currentIndex"], 2)
        self.assertEqual(active_res.get_json()["session"]["answers"], {str(questions[0]["id"]): "a"})

        # Fail attempt (all wrong) -> level 2 stays locked
        wrong_answers = {}
        with app.app_context():
            for q in questions:
                db_q = db.session.get(QuizQuestion, q["id"])
                wrong_answers[str(q["id"])] = "b" if db_q.correct_option == "a" else "a"

        fail_res = self.client.post(
            f"/quiz/sessions/{session_id}/submit",
            headers=headers,
            json={"answers": wrong_answers},
        )
        self.assertEqual(fail_res.status_code, 200)
        self.assertFalse(fail_res.get_json()["passed"])
        self.assertIsNone(fail_res.get_json()["unlockedNextLevel"])

        # Pass attempt (all right) -> level 2 unlocks, XP/Coins & B01 badge awarded
        retry_res = self.client.post(f"/quiz/levels/{levels[0]['id']}/start", headers=headers)
        retry_session = retry_res.get_json()["sessionId"]
        retry_qs = retry_res.get_json()["questions"]
        right_answers = {}
        with app.app_context():
            for q in retry_qs:
                right_answers[str(q["id"])] = db.session.get(QuizQuestion, q["id"]).correct_option

        pass_res = self.client.post(
            f"/quiz/sessions/{retry_session}/submit",
            headers=headers,
            json={"answers": right_answers},
        )
        self.assertEqual(pass_res.status_code, 200)
        body = pass_res.get_json()
        self.assertTrue(body["passed"])
        self.assertEqual(body["unlockedNextLevel"], 2)
        self.assertGreater(body["xpEarned"], 0)
        self.assertGreater(body["coinsEarned"], 0)
        self.assertTrue(body.get("ecoFact"))
        self.assertTrue(len(body.get("ecoFacts", [])) >= 1)
        self.assertTrue(any(b["code"] == "B01" for b in body["newBadges"]))

        # Weak topic from failed attempt triggers revision recommendations in /analytics/me
        # First attempt got 0/10 and second got 10/10 => 50% accuracy (< 70%)
        ana_me = self.client.get("/analytics/me", headers=headers)
        self.assertEqual(ana_me.status_code, 200)
        ana_body = ana_me.get_json()
        self.assertTrue(len(ana_body["weakTopics"]) >= 1)
        self.assertTrue(len(ana_body["revisionRecommendations"]) >= 1)
        self.assertIn("flashcardTopic", ana_body["revisionRecommendations"][0])

        # Reward transaction ledger records quiz XP and coins
        tx_res = self.client.get("/gamification/transactions", headers=headers)
        self.assertEqual(tx_res.status_code, 200)
        self.assertTrue(len(tx_res.get_json()["transactions"]) >= 1)

        with app.app_context():
            lv2 = Level.query.filter_by(level_number=2).one()
            self.assertTrue(UserLevelProgress.query.filter_by(user_id=self.s1_id, level_id=lv2.id).one().unlocked)
            self.assertEqual(UserBadge.query.filter_by(user_id=self.s1_id).count(), len(body["newBadges"]))

    def test_daily_quiz_is_deterministic_per_user_and_increments_streak(self):
        h1 = self._auth(self.s1_id)
        h2 = self._auth(self.s2_id)

        d1_a = self.client.get("/quiz/daily", headers=h1).get_json()
        d1_b = self.client.get("/quiz/daily", headers=h1).get_json()
        d2 = self.client.get("/quiz/daily", headers=h2).get_json()

        ids_1a = [q["id"] for q in d1_a["questions"]]
        ids_1b = [q["id"] for q in d1_b["questions"]]
        ids_2 = [q["id"] for q in d2["questions"]]

        self.assertEqual(ids_1a, ids_1b)
        self.assertNotEqual(ids_1a, ids_2)

        answers = {}
        with app.app_context():
            for qid in ids_1a:
                answers[str(qid)] = db.session.get(QuizQuestion, qid).correct_option
        sub_res = self.client.post(
            f"/quiz/sessions/{d1_a['sessionId']}/submit",
            headers=h1,
            json={"answers": answers},
        )
        self.assertEqual(sub_res.status_code, 200)
        self.assertGreaterEqual(sub_res.get_json()["streak"], 1)

    def test_challenge_local_evidence_idempotent_approval_leaderboard_and_analytics_export(self):
        s_headers = self._auth(self.s1_id)
        a_headers = self._auth(self.admin_id)

        challenges = self.client.get("/challenges", headers=s_headers).get_json()["challenges"]
        ch_id = challenges[0]["id"]

        png_buf = io.BytesIO()
        Image.new("RGB", (4, 4), color="green").save(png_buf, format="PNG")
        png_buf.seek(0)

        submit_res = self.client.post(
            f"/challenges/{ch_id}/submit",
            headers=s_headers,
            data={
                "reflection": "Carried a cloth bag all week for groceries.",
                "evidence": (png_buf, "bag.png"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(submit_res.status_code, 201)
        sub_id = submit_res.get_json()["submission"]["id"]

        with app.app_context():
            sub = db.session.get(ChallengeSubmission, sub_id)
            self.assertTrue(os.path.exists(os.path.join(app.config["CHALLENGE_UPLOAD_DIR"], sub.evidence_filename)))

        # Student cannot approve own challenge
        denied = self.client.patch(
            f"/admin/challenges/{sub_id}",
            headers=s_headers,
            json={"action": "approve"},
        )
        self.assertEqual(denied.status_code, 403)

        # Admin approves once; second approve rejected (409); awards B21 Action Starter & logs transaction
        approve_1 = self.client.patch(
            f"/admin/challenges/{sub_id}",
            headers=a_headers,
            json={"action": "approve", "feedback": "Great habit!"},
        )
        self.assertEqual(approve_1.status_code, 200)
        self.assertTrue(any(b["code"] == "B21" for b in approve_1.get_json()["newBadges"]))
        with app.app_context():
            self.assertEqual(RewardTransaction.query.filter_by(user_id=self.s1_id, source_type="challenge").count(), 1)
        approve_2 = self.client.patch(
            f"/admin/challenges/{sub_id}",
            headers=a_headers,
            json={"action": "approve"},
        )
        self.assertEqual(approve_2.status_code, 409)

        # Leaderboard reflects XP
        lb = self.client.get("/leaderboard?period=allTime", headers=s_headers)
        self.assertEqual(lb.status_code, 200)
        self.assertEqual(lb.get_json()["entries"][0]["id"], self.s1_id)

        # Analytics & export (CSV, Excel, PDF, JSON)
        self.assertEqual(self.client.get("/analytics/admin", headers=s_headers).status_code, 403)
        admin_ana = self.client.get("/analytics/admin", headers=a_headers)
        self.assertEqual(admin_ana.status_code, 200)
        self.assertEqual(admin_ana.get_json()["overview"]["approvedChallenges"], 1)

        csv_res = self.client.get("/analytics/export?format=csv", headers=s_headers)
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("text/csv", csv_res.content_type)
        self.assertIn("Category Slug", csv_res.get_data(as_text=True))

        xlsx_res = self.client.get("/analytics/export?format=xlsx", headers=s_headers)
        self.assertEqual(xlsx_res.status_code, 200)
        self.assertIn("spreadsheetml.sheet", xlsx_res.content_type)
        with zipfile.ZipFile(io.BytesIO(xlsx_res.data)) as zf:
            self.assertIn("xl/worksheets/sheet1.xml", zf.namelist())

        pdf_res = self.client.get("/analytics/export?format=pdf", headers=a_headers)
        self.assertEqual(pdf_res.status_code, 200)
        self.assertIn("application/pdf", pdf_res.content_type)
        self.assertTrue(pdf_res.data.startswith(b"%PDF-1.4"))
        self.assertIn(b"%%EOF", pdf_res.data)

        json_res = self.client.get("/analytics/export?format=json", headers=a_headers)
        self.assertEqual(json_res.status_code, 200)
        self.assertEqual(json_res.get_json()["scope"], "platform")
        self.assertIn("revisionRecommendations", json_res.get_json())


if __name__ == "__main__":
    unittest.main()
