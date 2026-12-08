from datetime import datetime

from flask import Blueprint, Response, g, jsonify, request
from sqlalchemy import case, desc, func

from auth_helpers import require_authenticated_user
from gamification_models import Challenge, ChallengeSubmission
from models import MissionCompletion, User, db
from quiz_models import Category, Level, QuizAttempt, QuizQuestion, QuizQuestionResult, UserLevelProgress
from report_exporter import build_csv_bytes, build_excel_bytes, build_pdf_bytes

analytics_bp = Blueprint("analytics", __name__)

CATEGORY_FLASHCARD_MAP = {
    "waste-management": "Dry and Wet Waste Management",
    "climate-change": "Air Quality Issues",
    "water-conservation": "Water Pollution",
    "energy-saving": "Air Quality Issues",
    "air-quality": "Air Quality Issues",
    "biodiversity": "Soil Degradation",
    "sustainable-lifestyle": "Plastic Waste Management",
    "pollution-control": "Water Pollution",
    "green-mobility": "Air Quality Issues",
    "circular-economy": "E-Waste",
}


def _build_revision_recommendations(user_id, topics):
    """Generate actionable study/quiz/challenge recommendations for weak topics (< 70%)."""
    weak_topics = sorted([t for t in topics if t["accuracy"] < 70], key=lambda item: item["accuracy"])
    if not weak_topics:
        return []

    passed_level_ids = set()
    if user_id is not None:
        passed_level_ids = {
            row[0]
            for row in db.session.query(UserLevelProgress.level_id)
            .filter_by(user_id=user_id, passed=True)
            .all()
        }

    categories_by_slug = {c.slug: c for c in Category.query.all()}
    levels = Level.query.order_by(Level.level_number).all()
    levels_by_cat = {}
    for lv in levels:
        levels_by_cat.setdefault(lv.category_id, []).append(lv)

    challenges_by_cat = {}
    for ch in Challenge.query.filter_by(active=True).order_by(Challenge.code).all():
        challenges_by_cat.setdefault(ch.category_slug, ch)

    recommendations = []
    for topic in weak_topics:
        slug = topic["category"]
        cat_obj = categories_by_slug.get(slug)
        next_level = None
        if cat_obj:
            cat_levels = levels_by_cat.get(cat_obj.id, [])
            next_level = next((lv for lv in cat_levels if lv.id not in passed_level_ids), cat_levels[0] if cat_levels else None)

        flashcard_topic = CATEGORY_FLASHCARD_MAP.get(slug, "Air Quality Issues")
        challenge = challenges_by_cat.get(slug)
        gap = round(max(0.0, 70.0 - float(topic["accuracy"])), 1)
        priority = "high" if topic["accuracy"] < 50 else "medium"
        action = (
            f"Accuracy is {topic['accuracy']}% ({gap}% below the 70% target). "
            f"Review the '{flashcard_topic}' flashcards and practice "
            + (f"Level {next_level.level_number} ({next_level.title})." if next_level else f"{topic['categoryName']} quizzes.")
        )

        recommendations.append({
            "category": slug,
            "categoryName": topic["categoryName"],
            "accuracy": topic["accuracy"],
            "priority": priority,
            "flashcardTopic": flashcard_topic,
            "nextLevelId": next_level.id if next_level else None,
            "nextLevelNumber": next_level.level_number if next_level else None,
            "nextLevelTitle": next_level.title if next_level else None,
            "suggestedChallenge": {
                "id": challenge.id,
                "code": challenge.code,
                "title": challenge.title,
            } if challenge else None,
            "recommendedAction": action,
        })
    return recommendations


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
    revision_recommendations = _build_revision_recommendations(user.id, topics)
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
        "revisionRecommendations": revision_recommendations,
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

    incorrect_expr = func.coalesce(
        func.sum(case((QuizQuestionResult.is_correct.is_(False), 1), else_=0)), 0
    ).label("incorrect_count")
    attempts_expr = func.count(QuizQuestionResult.id).label("attempts")
    freq_rows = (
        db.session.query(
            QuizQuestion.id,
            QuizQuestion.question,
            QuizQuestion.category,
            attempts_expr,
            incorrect_expr,
        )
        .join(QuizQuestionResult, QuizQuestionResult.question_id == QuizQuestion.id)
        .group_by(QuizQuestion.id, QuizQuestion.question, QuizQuestion.category)
        .having(incorrect_expr > 0)
        .order_by(desc("incorrect_count"), desc("attempts"))
        .limit(15)
        .all()
    )
    frequently_incorrect = []
    for row in freq_rows:
        q_att = int(row.attempts or 0)
        q_inc = int(row.incorrect_count or 0)
        frequently_incorrect.append({
            "questionId": row.id,
            "question": row.question,
            "category": row.category,
            "attempts": q_att,
            "incorrectCount": q_inc,
            "errorRate": round((q_inc / q_att) * 100, 1) if q_att else 0.0,
        })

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
        "frequentlyIncorrectQuestions": frequently_incorrect,
    })


@analytics_bp.get("/analytics/export")
@require_authenticated_user
def export_analytics():
    fmt = request.args.get("format", "csv").strip().lower()
    if fmt == "excel":
        fmt = "xlsx"
    if fmt not in ("csv", "xlsx", "pdf", "json"):
        return jsonify({"error": "Format must be csv, xlsx, pdf, or json"}), 400

    is_admin = g.current_user.role == "admin"
    target_user_id = None if is_admin else g.current_user.id
    topics = _topic_stats_for_user(target_user_id)
    weak_topics = [t for t in topics if t["accuracy"] < 70]
    recommendations = _build_revision_recommendations(target_user_id, topics)
    metadata = {
        "scope": "platform" if is_admin else "student",
        "user": g.current_user.email,
        "generatedAt": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
    }

    if fmt == "json":
        return jsonify({
            **metadata,
            "topics": topics,
            "weakTopics": weak_topics,
            "revisionRecommendations": recommendations,
        })

    if fmt == "xlsx":
        payload = build_excel_bytes(topics, recommendations=recommendations, metadata=metadata)
        return Response(
            payload,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=ecoquest_analytics.xlsx"},
        )

    if fmt == "pdf":
        payload = build_pdf_bytes(topics, recommendations=recommendations, metadata=metadata)
        return Response(
            payload,
            mimetype="application/pdf",
            headers={"Content-Disposition": "attachment; filename=ecoquest_analytics.pdf"},
        )

    return Response(
        build_csv_bytes(topics),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=ecoquest_analytics.csv"},
    )
