import csv
import io

from flask import Blueprint, Response, g, jsonify, request
from sqlalchemy import case, func

from auth_helpers import require_authenticated_user
from gamification_models import ChallengeSubmission
from models import MissionCompletion, User, db
from quiz_models import Category, QuizAttempt, UserLevelProgress

analytics_bp = Blueprint("analytics", __name__)


def _topic_stats_for_user(user_id=None):
    """Run aggregated SQL query for topic-wise quiz statistics."""
    query = db.session.query(
        QuizAttempt.category,
        func.count(QuizAttempt.id).label("attempts"),
        func.coalesce(func.sum(QuizAttempt.correct), 0).label("total_correct"),
        func.coalesce(func.sum(QuizAttempt.total), 0).label("total_questions"),
        func.coalesce(func.avg(QuizAttempt.score_percentage), 0).label("avg_score"),
        func.coalesce(func.max(QuizAttempt.score_percentage), 0).label("best_score"),
        func.coalesce(
            func.sum(case((QuizAttempt.passed.is_(True), 1), else_=0)), 0
        ).label("passed_count"),
    )
    if user_id is not None:
        query = query.filter(QuizAttempt.user_id == user_id)

    rows = query.group_by(QuizAttempt.category).order_by(QuizAttempt.category).all()
    category_names = {c.slug: c.name for c in Category.query.all()}

    topics = []
    for row in rows:
        total_q = int(row.total_questions or 0)
        total_c = int(row.total_correct or 0)
        accuracy = round((total_c / total_q) * 100, 1) if total_q else 0.0
        topics.append({
            "category": row.category,
            "categoryName": category_names.get(row.category, row.category.replace("-", " ").title()),
            "attempts": int(row.attempts or 0),
            "totalCorrect": total_c,
            "totalQuestions": total_q,
            "accuracy": accuracy,
            "avgScore": round(float(row.avg_score or 0), 1),
            "bestScore": int(row.best_score or 0),
            "passedCount": int(row.passed_count or 0),
        })
    return topics


@analytics_bp.get("/analytics/me")
@require_authenticated_user
def my_analytics():
    user = g.current_user
    topics = _topic_stats_for_user(user.id)
    weak_topics = [t for t in topics if t["accuracy"] < 70]
    levels_passed = UserLevelProgress.query.filter_by(user_id=user.id, passed=True).count()
    missions_completed = MissionCompletion.query.filter_by(user_id=user.id).count()
    challenges_approved = ChallengeSubmission.query.filter_by(
        user_id=user.id, status="approved"
    ).count()

    return jsonify({
        "xp": user.xp or 0,
        "ecoCoins": user.eco_coins or 0,
        "levelsPassed": levels_passed,
        "missionsCompleted": missions_completed,
        "challengesApproved": challenges_approved,
        "topics": topics,
        "weakTopics": weak_topics,
    })


@analytics_bp.get("/analytics/admin")
@require_authenticated_user
def admin_analytics():
    if g.current_user.role != "admin":
        return jsonify({"error": "Admin access required"}), 403

    total_users = User.query.count()
    active_users = User.query.filter_by(is_active=True).count()
    quiz_agg = db.session.query(
        func.count(QuizAttempt.id).label("attempts"),
        func.coalesce(func.avg(QuizAttempt.score_percentage), 0).label("avg_score"),
        func.coalesce(func.sum(case((QuizAttempt.passed.is_(True), 1), else_=0)), 0).label("passed"),
    ).one()

    challenge_agg = dict(
        db.session.query(ChallengeSubmission.status, func.count(ChallengeSubmission.id))
        .group_by(ChallengeSubmission.status)
        .all()
    )

    topics = _topic_stats_for_user(user_id=None)
    attempts_total = int(quiz_agg.attempts or 0)
    passed_total = int(quiz_agg.passed or 0)

    return jsonify({
        "overview": {
            "totalUsers": total_users,
            "activeUsers": active_users,
            "quizAttempts": attempts_total,
            "quizPassRate": round((passed_total / attempts_total) * 100, 1) if attempts_total else 0.0,
            "avgQuizScore": round(float(quiz_agg.avg_score or 0), 1),
            "pendingChallenges": int(challenge_agg.get("pending", 0)),
            "approvedChallenges": int(challenge_agg.get("approved", 0)),
            "rejectedChallenges": int(challenge_agg.get("rejected", 0)),
        },
        "topics": topics,
    })


@analytics_bp.get("/analytics/export")
@require_authenticated_user
def export_analytics():
    fmt = request.args.get("format", "csv").strip().lower()
    if fmt not in ("csv", "json"):
        return jsonify({"error": "Format must be csv or json"}), 400

    is_admin = g.current_user.role == "admin"
    topics = _topic_stats_for_user(None if is_admin else g.current_user.id)

    if fmt == "json":
        payload = {
            "scope": "platform" if is_admin else "student",
            "user": g.current_user.email,
            "topics": topics,
        }
        return jsonify(payload)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Category Slug", "Category Name", "Attempts",
        "Correct Answers", "Total Questions", "Accuracy (%)",
        "Average Score (%)", "Best Score (%)", "Passed Attempts",
    ])
    for t in topics:
        writer.writerow([
            t["category"], t["categoryName"], t["attempts"],
            t["totalCorrect"], t["totalQuestions"], t["accuracy"],
            t["avgScore"], t["bestScore"], t["passedCount"],
        ])

    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=ecoquest_analytics.csv"},
    )
