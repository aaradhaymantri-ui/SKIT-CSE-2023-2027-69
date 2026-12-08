import os
import unittest

os.environ.setdefault("DATABASE_URL", "sqlite://")

from app import app, create_access_token, db
from models import User
from quiz_models import QuizAttempt, QuizQuestion


class QuizTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        with app.app_context():
            db.drop_all()
            db.create_all()
            self.user = User(
                name="Quiz Student",
                username="quiz-student",
                email="quiz@example.test",
                role="user",
            )
            self.user.set_password("correct horse battery staple")
            self.q1 = QuizQuestion(
                category="waste",
                question="Which bin is used for plastic bottles?",
                option_a="Organic",
                option_b="Recyclable",
                option_c="Hazardous",
                option_d="Electronic",
                correct_option="b",
            )
            self.q2 = QuizQuestion(
                category="energy",
                question="Which is renewable?",
                option_a="Coal",
                option_b="Diesel",
                option_c="Solar",
                option_d="Gas",
                correct_option="c",
            )
            db.session.add_all([self.user, self.q1, self.q2])
            db.session.commit()
            self.user_id = self.user.id
            self.q1_id = self.q1.id
            self.q2_id = self.q2.id
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()

    def test_get_questions_omits_correct_option_and_filters_by_category(self):
        res = self.client.get("/quiz/questions?category=waste&limit=5")
        self.assertEqual(res.status_code, 200)
        items = res.get_json()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], self.q1_id)
        self.assertNotIn("correct_option", items[0])

    def test_submit_quiz_requires_authentication(self):
        res = self.client.post(
            "/quiz/submit",
            json={"answers": {str(self.q1_id): "b"}, "category": "waste"},
        )
        self.assertEqual(res.status_code, 401)

    def test_submit_quiz_scores_server_side_and_persists_attempt(self):
        with app.app_context():
            token = create_access_token(db.session.get(User, self.user_id))
        res = self.client.post(
            "/quiz/submit",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "answers": {str(self.q1_id): "b", str(self.q2_id): "a"},
                "category": "general",
            },
        )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data, {"correct": 1, "total": 2, "points": 10})
        with app.app_context():
            attempt = QuizAttempt.query.filter_by(user_id=self.user_id).one()
            self.assertEqual(attempt.correct, 1)
            self.assertEqual(attempt.total, 2)
            self.assertEqual(attempt.points_earned, 10)


if __name__ == "__main__":
    unittest.main()
