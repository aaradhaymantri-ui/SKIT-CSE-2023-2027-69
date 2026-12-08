import random

import jwt
from flask import Blueprint, current_app, jsonify, request

from models import db, User
from quiz_models import QuizQuestion, QuizAttempt

quiz_bp = Blueprint("quiz", __name__)

POINTS_PER_CORRECT = 10
JWT_ISSUER = "ecoquest-api"
JWT_AUDIENCE = "ecoquest-client"


def get_current_user():
    """Validate Bearer JWT issued by app.py and return active User or None."""
    scheme, separator, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not separator or not token:
        return None

    secret = current_app.config.get("JWT_SECRET_KEY") or current_app.config.get("SECRET_KEY")
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
        )
    except jwt.InvalidTokenError:
        return None

    user_id = payload.get("sub") if isinstance(payload, dict) else None
    if not isinstance(user_id, str) or not user_id.isdecimal():
        return None
    user = db.session.get(User, int(user_id))
    if not user or not user.is_active:
        return None
    return user


@quiz_bp.get("/quiz/questions")
def get_questions():
    category = request.args.get("category")
    try:
        limit = max(1, min(int(request.args.get("limit", 10)), 20))
    except ValueError:
        limit = 10

    query = QuizQuestion.query
    if category:
        query = query.filter_by(category=category.strip())

    questions = query.all()
    random.shuffle(questions)
    return jsonify([q.to_dict() for q in questions[:limit]])


@quiz_bp.post("/quiz/submit")
def submit_quiz():
    user = get_current_user()
    if user is None:
        return jsonify({"error": "Please sign in to submit the quiz"}), 401

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid quiz submission payload"}), 400
    answers = data.get("answers")
    if not isinstance(answers, dict) or not answers:
        return jsonify({"error": "No answers submitted"}), 400

    try:
        ids = [int(i) for i in answers.keys()]
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid question id"}), 400

    questions = QuizQuestion.query.filter(QuizQuestion.id.in_(ids)).all()
    if not questions:
        return jsonify({"error": "No matching quiz questions found"}), 404

    correct = sum(
        1
        for q in questions
        if isinstance(answers.get(str(q.id)), str)
        and answers.get(str(q.id)).strip().lower() == q.correct_option
    )
    points = correct * POINTS_PER_CORRECT

    db.session.add(QuizAttempt(
        user_id=user.id,
        category=str(data.get("category") or "general").strip()[:60] or "general",
        total=len(questions),
        correct=correct,
        points_earned=points,
    ))
    db.session.commit()
    return jsonify({"correct": correct, "total": len(questions), "points": points})
