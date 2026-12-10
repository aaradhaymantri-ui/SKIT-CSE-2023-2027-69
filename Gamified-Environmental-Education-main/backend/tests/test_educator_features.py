import os
import unittest
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")

from app import app, create_access_token, db
from gamification_models import RewardTransaction
from models import User
from quiz_models import QuizAttempt


class EducatorDashboardAndGameCreatorTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        with app.app_context():
            db.drop_all()
            db.create_all()
            self.admin = self._make_user("admin@eco.test", "admin", "admin", is_super_admin=True)
            self.s1 = self._make_user("s1@eco.test", "s1", "user", class_name="Class 8A", school="Green High", xp=120)
            self.s2 = self._make_user("s2@eco.test", "s2", "user", class_name="Class 8B", school="Green High", xp=30)
            db.session.add(
                QuizAttempt(
                    user_id=self.s1.id,
                    category="waste-management",
                    total=5,
                    correct=4,
                    score_percentage=80,
                    passed=True,
                    points_earned=40,
                    xp_earned=40,
                    coins_earned=8,
                )
            )
            db.session.add(
                QuizAttempt(
                    user_id=self.s2.id,
                    category="waste-management",
                    total=5,
                    correct=2,
                    score_percentage=40,
                    passed=False,
                    points_earned=20,
                    xp_earned=20,
                    coins_earned=4,
                )
            )
            db.session.commit()
            self.admin_id = self.admin.id
            self.s1_id = self.s1.id
            self.s2_id = self.s2.id
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()

    @staticmethod
    def _make_user(email, username, role, class_name=None, school=None, xp=0, is_super_admin=False):
        u = User(
            name=username.upper(),
            username=username,
            email=email,
            role=role,
            class_name=class_name,
            school=school,
            xp=xp,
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

    def test_educator_endpoints_require_admin_role(self):
        u_headers = self._auth(self.s1_id)
        for path in ("/admin/teacher-dashboard", "/admin/class-dashboard", "/admin/custom-games"):
            self.assertEqual(self.client.get(path, headers=u_headers).status_code, 403)
        self.assertEqual(
            self.client.post("/admin/missions", headers=u_headers, json={"title": "X", "description": "Y"}).status_code,
            403,
        )

    def test_teacher_dashboard_and_mission_assignment(self):
        a_headers = self._auth(self.admin_id)
        u_headers = self._auth(self.s1_id)

        m_res = self.client.post(
            "/admin/missions",
            headers=a_headers,
            json={
                "title": "Plastic-Free Lunch",
                "description": "Bring a reusable tiffin box today.",
                "frequency": "daily",
                "points": 30,
                "className": "Class 8A",
            },
        )
        self.assertEqual(m_res.status_code, 201)
        m_id = m_res.get_json()["mission"]["id"]

        td_res = self.client.get("/admin/teacher-dashboard", headers=a_headers)
        self.assertEqual(td_res.status_code, 200)
        td = td_res.get_json()
        self.assertEqual(td["overview"]["totalStudents"], 2)
        self.assertEqual(td["overview"]["activeMissions"], 1)
        self.assertTrue(any(s["id"] == self.s2_id for s in td["needsSupport"]))

        # Student sees active mission
        stu_missions = self.client.get("/missions", headers=u_headers).get_json()["missions"]
        self.assertEqual(len(stu_missions), 1)

        # Pause mission
        pause = self.client.patch(f"/admin/missions/{m_id}", headers=a_headers, json={"active": False})
        self.assertEqual(pause.status_code, 200)
        self.assertFalse(pause.get_json()["mission"]["active"])

    def test_class_dashboard_grouping_filter_and_class_assignment(self):
        a_headers = self._auth(self.admin_id)

        all_res = self.client.get("/admin/class-dashboard", headers=a_headers)
        self.assertEqual(all_res.status_code, 200)
        body = all_res.get_json()
        self.assertEqual(body["overview"]["totalClasses"], 2)
        self.assertEqual(len(body["students"]), 2)

        filtered = self.client.get("/admin/class-dashboard?className=Class%208A", headers=a_headers)
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual([s["id"] for s in filtered.get_json()["students"]], [self.s1_id])

        # Move s2 into Class 8A
        move_res = self.client.patch(
            f"/admin/students/{self.s2_id}/class",
            headers=a_headers,
            json={"className": "Class 8A", "school": "Green High"},
        )
        self.assertEqual(move_res.status_code, 200)
        after = self.client.get("/admin/class-dashboard?className=Class%208A", headers=a_headers).get_json()
        self.assertEqual(len(after["students"]), 2)

    def test_custom_game_creator_all_three_types_and_student_play_scoring(self):
        a_headers = self._auth(self.admin_id)
        u_headers = self._auth(self.s1_id)

        # Invalid game config rejected
        bad = self.client.post(
            "/admin/custom-games",
            headers=a_headers,
            json={"title": "Bad", "gameType": "quiz", "config": {"questions": []}},
        )
        self.assertEqual(bad.status_code, 400)

        # 1. Custom Quiz
        quiz_res = self.client.post(
            "/admin/custom-games",
            headers=a_headers,
            json={
                "title": "Water Quiz",
                "gameType": "quiz",
                "xpReward": 40,
                "config": {
                    "questions": [
                        {"prompt": "Best way to water plants?", "options": ["Morning drip", "Noon hose"], "correctIndex": 0}
                    ]
                },
            },
        )
        self.assertEqual(quiz_res.status_code, 201)
        quiz_id = quiz_res.get_json()["game"]["id"]

        # Student fetch hides correctIndex
        pub_quiz = self.client.get(f"/custom-games/{quiz_id}", headers=u_headers).get_json()["game"]
        self.assertNotIn("correctIndex", pub_quiz["config"]["questions"][0])

        play_quiz = self.client.post(
            f"/custom-games/{quiz_id}/submit",
            headers=u_headers,
            json={"answers": {"0": 0}},
        )
        self.assertEqual(play_quiz.status_code, 200)
        self.assertEqual(play_quiz.get_json()["xpEarned"], 40)

        # 2. Custom Word Puzzle
        wp_res = self.client.post(
            "/admin/custom-games",
            headers=a_headers,
            json={
                "title": "Green Words",
                "gameType": "word_puzzle",
                "xpReward": 20,
                "config": {"words": [{"word": "SOLAR", "clue": "Energy from the sun", "fact": "Clean power"}]},
            },
        )
        self.assertEqual(wp_res.status_code, 201)
        wp_id = wp_res.get_json()["game"]["id"]
        play_wp = self.client.post(f"/custom-games/{wp_id}/submit", headers=u_headers, json={"answers": {"0": "solar"}})
        self.assertEqual(play_wp.status_code, 200)
        self.assertEqual(play_wp.get_json()["correct"], 1)

        # 3. Custom Drag & Drop
        dd_res = self.client.post(
            "/admin/custom-games",
            headers=a_headers,
            json={
                "title": "Sort Trash",
                "gameType": "drag_and_drop",
                "xpReward": 30,
                "config": {
                    "bins": ["Recyclable", "Organic"],
                    "items": [{"name": "Glass Jar", "bin": "Recyclable"}],
                },
            },
        )
        self.assertEqual(dd_res.status_code, 201)
        dd_id = dd_res.get_json()["game"]["id"]
        play_dd = self.client.post(
            f"/custom-games/{dd_id}/submit",
            headers=u_headers,
            json={"answers": {"Glass Jar": "Recyclable"}},
        )
        self.assertEqual(play_dd.status_code, 200)
        self.assertEqual(play_dd.get_json()["xpEarned"], 30)

        with app.app_context():
            tx_count = RewardTransaction.query.filter_by(user_id=self.s1_id, source_type="custom_game").count()
            self.assertEqual(tx_count, 3)

    def test_teacher_signup_with_code_and_portal_signin(self):
        prev_code = app.config.get("TEACHER_ACCESS_CODE", "")
        app.config["TEACHER_ACCESS_CODE"] = "SECRET-TEACHER-CODE"
        try:
            with patch("app.verify_supabase_email_token", return_value=True):
                bad_code = self.client.post(
                    "/signup",
                    headers={"Authorization": "Bearer ok"},
                    json={
                        "name": "Wrong Code Teacher",
                        "phone": "+919876543210",
                        "email": "wrongcode@eco.test",
                        "password": "a secure password",
                        "accountType": "teacher",
                        "teacherCode": "NOPE",
                    },
                )
                self.assertEqual(bad_code.status_code, 403)

                ok_res = self.client.post(
                    "/signup",
                    headers={"Authorization": "Bearer ok"},
                    json={
                        "name": "Real Teacher",
                        "phone": "+919876543211",
                        "email": "teacher1@eco.test",
                        "password": "a secure password",
                        "accountType": "teacher",
                        "teacherCode": "SECRET-TEACHER-CODE",
                    },
                )
                self.assertEqual(ok_res.status_code, 201)
                teacher_user = ok_res.get_json()["user"]
                self.assertEqual(teacher_user["role"], "teacher")
                self.assertEqual(teacher_user["account_type"], "teacher")
                self.assertEqual(teacher_user["teacher_status"], "approved")
        finally:
            app.config["TEACHER_ACCESS_CODE"] = prev_code

        wrong_portal = self.client.post(
            "/signin",
            headers={"Origin": "http://localhost:5173"},
            json={"email": "teacher1@eco.test", "password": "a secure password", "portal": "student"},
        )
        self.assertEqual(wrong_portal.status_code, 403)

        right_portal = self.client.post(
            "/signin",
            headers={"Origin": "http://localhost:5173"},
            json={"email": "teacher1@eco.test", "password": "a secure password", "portal": "teacher"},
        )
        self.assertEqual(right_portal.status_code, 200)
        t_token = right_portal.get_json()["accessToken"]
        t_headers = {"Authorization": f"Bearer {t_token}"}

        self.assertEqual(self.client.get("/admin/teacher-dashboard", headers=t_headers).status_code, 200)
        self.assertEqual(self.client.get("/admin/class-dashboard", headers=t_headers).status_code, 200)
        self.assertEqual(self.client.get("/admin/users", headers=t_headers).status_code, 403)

        # Student cannot sign in using Teacher portal
        stu_wrong = self.client.post(
            "/signin",
            headers={"Origin": "http://localhost:5173"},
            json={"email": "s1@eco.test", "password": "correct horse battery staple", "portal": "teacher"},
        )
        self.assertEqual(stu_wrong.status_code, 403)

    def test_pending_teacher_requires_admin_approval(self):
        with patch("app.verify_supabase_email_token", return_value=True):
            pending_res = self.client.post(
                "/signup",
                headers={"Authorization": "Bearer ok"},
                json={
                    "name": "Pending Teacher",
                    "phone": "+919876543212",
                    "email": "pendingteacher@eco.test",
                    "password": "a secure password",
                    "accountType": "teacher",
                },
            )
        self.assertEqual(pending_res.status_code, 201)
        pending_user = pending_res.get_json()["user"]
        self.assertEqual(pending_user["role"], "user")
        self.assertEqual(pending_user["account_type"], "teacher")
        self.assertEqual(pending_user["teacher_status"], "pending")

        blocked = self.client.post(
            "/signin",
            headers={"Origin": "http://localhost:5173"},
            json={"email": "pendingteacher@eco.test", "password": "a secure password", "portal": "teacher"},
        )
        self.assertEqual(blocked.status_code, 403)

        approve = self.client.patch(
            f"/admin/users/{pending_user['id']}",
            headers=self._auth(self.admin_id),
            json={"teacher_status": "approved"},
        )
        self.assertEqual(approve.status_code, 200)
        self.assertEqual(approve.get_json()["user"]["role"], "teacher")
        self.assertEqual(approve.get_json()["user"]["teacher_status"], "approved")

        allowed = self.client.post(
            "/signin",
            headers={"Origin": "http://localhost:5173"},
            json={"email": "pendingteacher@eco.test", "password": "a secure password", "portal": "teacher"},
        )
        self.assertEqual(allowed.status_code, 200)


if __name__ == "__main__":
    unittest.main()
