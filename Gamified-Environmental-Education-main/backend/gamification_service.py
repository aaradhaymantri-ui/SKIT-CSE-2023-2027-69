from datetime import datetime, timedelta

from sqlalchemy import func

from gamification_models import Badge, ChallengeSubmission, UserBadge
from models import MissionCompletion, db
from quiz_models import QuizAttempt, UserLevelProgress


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


def award_xp_and_coins(user, xp_delta=0, coin_delta=0):
    """Persist XP and Eco Coin rewards on the user record."""
    user.xp = (user.xp or 0) + max(0, int(xp_delta))
    user.eco_coins = (user.eco_coins or 0) + max(0, int(coin_delta))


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
    perfect_scores = QuizAttempt.query.filter(
        QuizAttempt.user_id == user.id,
        QuizAttempt.score_percentage >= 100,
    ).count()
    approved_challenges = ChallengeSubmission.query.filter_by(
        user_id=user.id, status="approved"
    ).count()
    streak = calculate_user_streak(user.id)

    category_approved = dict(
        db.session.query(
            ChallengeSubmission.challenge_id,
            func.count(ChallengeSubmission.id),
        )
        .filter_by(user_id=user.id, status="approved")
        .group_by(ChallengeSubmission.challenge_id)
        .all()
    )
    del category_approved  # category-specific totals queried below only if needed

    def approved_for_category(slug):
        from gamification_models import Challenge

        return (
            ChallengeSubmission.query.join(Challenge)
            .filter(
                ChallengeSubmission.user_id == user.id,
                ChallengeSubmission.status == "approved",
                Challenge.category_slug == slug,
            )
            .count()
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
    newly_unlocked = []
    for badge in badges:
        if badge.id in existing_ids:
            continue

        ctype = badge.criteria_type
        t = badge.threshold
        eligible = False
        if ctype == "levels_passed":
            eligible = passed_levels >= t
        elif ctype == "streak_days":
            eligible = streak >= t
        elif ctype == "levels_passed_80":
            eligible = passed_80 >= t
        elif ctype == "daily_quizzes":
            eligible = daily_quizzes >= t
        elif ctype == "challenges_approved":
            eligible = approved_challenges >= t
        elif ctype == "water_challenges":
            eligible = approved_for_category("water-conservation") >= t
        elif ctype == "waste_challenges":
            eligible = approved_for_category("waste-management") >= t
        elif ctype == "energy_challenges":
            eligible = approved_for_category("energy-saving") >= t
        elif ctype == "perfect_score":
            eligible = perfect_scores >= t
        elif ctype == "comeback_pass":
            eligible = comeback_ok
        elif ctype == "night_quiz":
            eligible = attempt is not None and hour >= 21
        elif ctype == "early_quiz":
            eligible = attempt is not None and hour < 7
        elif ctype == "eco_coins":
            eligible = (user.eco_coins or 0) >= t
        elif ctype == "xp_total":
            eligible = (user.xp or 0) >= t

        if eligible:
            db.session.add(UserBadge(user_id=user.id, badge_id=badge.id))
            existing_ids.add(badge.id)
            newly_unlocked.append(badge.to_dict())

    return newly_unlocked
