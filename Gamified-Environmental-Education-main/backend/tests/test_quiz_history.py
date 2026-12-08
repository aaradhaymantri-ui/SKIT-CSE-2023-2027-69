import os
import unittest

os.environ.setdefault("DATABASE_URL", "sqlite://")

from app import app, create_access_token, db
from models import User
from quiz_models import Level
from seed_quiz import seed_all


class QuizHistoryAndAttemptDetailTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        with app.app_context():
            db.drop_all()
            db.create_all()
            self.s1 = User(name="Student One", username="s1", email="s1@eco.test", role="user")
            self.s1.set_password("correct horse battery staple")
            self.s2 = User(name="Student Two", username="s2", email="s2@eco.test", role="user")
            self.s2.set_password("correct horse battery staple")
            db.session.add_all([self.s1, self.s2])
            db.session.flush()
            self.s1_id = self.s1.id
            self.s2_id = self.s2.id
            seed_all()
            self.level1_id = Level.query.filter_by(level_number=1).first().id
            db.session.commit()
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()

    @staticmethod
    def _auth(user_id):
        with app.app_context():
            return {"Authorization": f"Bearer {create_access_token(db.session.get(User, user_id))}"}

    def test_quiz_history_attempt_detail_ecofact_and_user_isolation(self):
        start_res = self.client.post(
            f"/quiz/levels/{self.level1_id}/start",
            headers=self._auth(self.s1_id),
        )
        self.assertEqual(start_res.status_code, 201)
        payload = start_res.get_json()
        session_id = payload["sessionId"]
        answers = {str(q["id"]): "a" for q in payload["questions"]}

        submit_res = self.client.post(
            f"/quiz/sessions/{session_id}/submit",
            headers=self._auth(self.s1_id),
            json={"answers": answers},
        )
        self.assertEqual(submit_res.status_code, 200)
        result = submit_res.get_json()
        self.assertTrue(result["ecoFact"])
        attempt_id = result["attemptId"]

        hist_res = self.client.get("/quiz/history", headers=self._auth(self.s1_id))
        self.assertEqual(hist_res.status_code, 200)
        attempts = hist_res.get_json()["attempts"]
        self.assertEqual(len(attempts), 1)
        self.assertEqual(attempts[0]["attemptId"], attempt_id)
        self.assertEqual(attempts[0]["levelNumber"], 1)

        detail_res = self.client.get(
            f"/quiz/attempts/{attempt_id}",
            headers=self._auth(self.s1_id),
        )
        self.assertEqual(detail_res.status_code, 200)
        detail = detail_res.get_json()
        self.assertTrue(detail["ecoFact"])
        self.assertEqual(len(detail["breakdown"]), len(payload["questions"]))

        # Another student must not be able to read student1's attempt detail
        other_res = self.client.get(
            f"/quiz/attempts/{attempt_id}",
            headers=self._auth(self.s2_id),
        )
        self.assertEqual(other_res.status_code, 404)


if __name__ == "__main__":
    unittest.main()
