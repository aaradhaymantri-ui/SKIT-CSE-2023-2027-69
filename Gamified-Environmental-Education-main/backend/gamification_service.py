from datetime import datetime, timedelta

from sqlalchemy import func

from gamification_models import Badge, Challenge, ChallengeSubmission, RewardTransaction, UserBadge
from models import MissionCompletion, db
from quiz_models import QuizAttempt, UserLevelProgress

CATEGORY_CHALLENGE_CRITERIA = {
    "water_challenges": "water-conservation",
    "waste_challenges": "waste-management",
    "energy_challenges": "energy-saving",
    "climate_challenges": "climate-change",
    "air_challenges": "air-quality",
    "biodiversity_challenges": "biodiversity",
    "lifestyle_challenges": "sustainable-lifestyle",
    "pollution_challenges": "pollution-control",
    "mobility_challenges": "green-mobility",
    "circular_challenges": "circular-economy",
}


def calculate_user_streak(user_id):
    """Calculate active daily streak from mission completions and daily quizzes."""
    mission_dates = {
        row[0].date()
        for row in db.session.query(MissionCompletion.completed_at)
        .filter_by(user_id=user_id)
        .all()
        if row[0] is not None
    }
    daily_quiz_dates = {
        row[0].date()
        for row in db.session.query(QuizAttempt.created_at)
        .filter_by(user_id=user_id, is_daily=True)
        .all()
        if row[0] is not None
    }
    activity_dates = sorted(mission_dates | daily_quiz_dates, reverse=True)
    today = datetime.utcnow().date()
    if activity_dates and activity_dates[0] == today - timedelta(days=1):
        today -= timedelta(days=1)

    streak = 0
    expected_day = today
    for day in activity_dates:
        if day == expected_day:
            streak += 1
            expected_day -= timedelta(days=1)
        elif day < expected_day:
            break
    return streak


def award_xp_and_coins(
    user,
    xp_delta=0,
    coin_delta=0,
    source_type="system",
    source_id=None,
    description="",
):
    """Persist XP and Eco Coin rewards and record an audit transaction."""
    xp_gain = max(0, int(xp_delta))
    coin_gain = max(0, int(coin_delta))
    user.xp = (user.xp or 0) + xp_gain
    user.eco_coins = (user.eco_coins or 0) + coin_gain
    if xp_gain > 0 or coin_gain > 0:
        tx = RewardTransaction(
            user_id=user.id,
            xp_delta=xp_gain,
            coin_delta=coin_gain,
            balance_xp=user.xp,
            balance_coins=user.eco_coins,
            source_type=source_type or "system",
            source_id=source_id,
            description=(description or f"{source_type} reward")[:250],
        )
        db.session.add(tx)
        return tx
    return None


def evaluate_and_award_badges(user, attempt=None):
    """Idempotently check badge criteria for a user and return newly awarded badges."""
    existing_ids = {
        row[0]
        for row in db.session.query(UserBadge.badge_id).filter_by(user_id=user.id).all()
    }
    badges = Badge.query.order_by(Badge.id).all()
    if not badges:
        return []

    passed_levels = UserLevelProgress.query.filter_by(user_id=user.id, passed=True).count()
    passed_80 = UserLevelProgress.query.filter(
        UserLevelProgress.user_id == user.id,
        UserLevelProgress.passed.is_(True),
        UserLevelProgress.best_score >= 80,
    ).count()
    daily_quizzes = QuizAttempt.query.filter_by(user_id=user.id, is_daily=True).count()
    total_quizzes = QuizAttempt.query.filter_by(user_id=user.id).count()
    missions_completed = MissionCompletion.query.filter_by(user_id=user.id).count()
    perfect_scores = QuizAttempt.query.filter(
        QuizAttempt.user_id == user.id,
        QuizAttempt.score_percentage >= 100,
    ).count()
    approved_challenges = ChallengeSubmission.query.filter_by(
        user_id=user.id, status="approved"
    ).count()
    streak = calculate_user_streak(user.id)

    category_approved_counts = dict(
        db.session.query(
            Challenge.category_slug,
            func.count(ChallengeSubmission.id),
        )
        .join(Challenge, ChallengeSubmission.challenge_id == Challenge.id)
        .filter(
            ChallengeSubmission.user_id == user.id,
            ChallengeSubmission.status == "approved",
        )
        .group_by(Challenge.category_slug)
        .all()
    )

    comeback_ok = False
    if attempt and attempt.passed and attempt.level_id:
        prior_fails = QuizAttempt.query.filter(
            QuizAttempt.user_id == user.id,
            QuizAttempt.level_id == attempt.level_id,
            QuizAttempt.passed.is_(False),
        ).count()
        comeback_ok = prior_fails >= 2

    hour = datetime.now().hour
    metrics = {
        "levels_passed": passed_levels,
        "streak_days": streak,
        "levels_passed_80": passed_80,
        "daily_quizzes": daily_quizzes,
        "total_quizzes": total_quizzes,
        "missions_completed": missions_completed,
        "challenges_approved": approved_challenges,
        "perfect_score": perfect_scores,
        "comeback_pass": 1 if comeback_ok else 0,
        "night_quiz": 1 if (attempt is not None and hour >= 21) else 0,
        "early_quiz": 1 if (attempt is not None and hour < 7) else 0,
        "eco_coins": user.eco_coins or 0,
        "xp_total": user.xp or 0,
    }
    for ctype, slug in CATEGORY_CHALLENGE_CRITERIA.items():
        metrics[ctype] = int(category_approved_counts.get(slug, 0))

    newly_unlocked = []
    for badge in badges:
        if badge.id in existing_ids:
            continue

        value = metrics.get(badge.criteria_type)
        if value is not None and value >= badge.threshold:
            db.session.add(UserBadge(user_id=user.id, badge_id=badge.id))
            existing_ids.add(badge.id)
            newly_unlocked.append(badge.to_dict())

    return newly_unlocked
