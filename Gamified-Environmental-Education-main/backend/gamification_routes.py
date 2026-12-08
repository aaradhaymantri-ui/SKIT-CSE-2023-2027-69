from datetime import datetime, time, timedelta
import io
import os
import uuid

from flask import Blueprint, current_app, g, jsonify, request
from PIL import Image, UnidentifiedImageError
from sqlalchemy import and_, desc, func
from sqlalchemy.orm import joinedload

from auth_helpers import require_authenticated_user
from gamification_models import Badge, Challenge, ChallengeSubmission, RewardTransaction, UserBadge
from gamification_service import (
    award_xp_and_coins,
    calculate_user_streak,
    evaluate_and_award_badges,
)
from models import MissionCompletion, User, db
from quiz_models import QuizAttempt, UserLevelProgress

gamification_bp = Blueprint("gamification", __name__)

ALLOWED_IMAGE_FORMATS = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
    ".webp": "WEBP",
}
ALLOWED_EVIDENCE_EXTS = set(ALLOWED_IMAGE_FORMATS) | {".pdf"}
MAX_EVIDENCE_BYTES = 2 * 1024 * 1024
MAX_IMAGE_DIMENSION = 10000


def _validate_evidence_payload(ext, raw):
    """Validate uploaded evidence image with Pillow or verify PDF header."""
    if ext in ALLOWED_IMAGE_FORMATS:
        expected_format = ALLOWED_IMAGE_FORMATS[ext]
        try:
            with Image.open(io.BytesIO(raw)) as img:
                if img.format != expected_format:
                    return f"Image contents do not match {ext} format"
                img.verify()
            with Image.open(io.BytesIO(raw)) as img:
                width, height = img.size
                if width <= 0 or height <= 0 or width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
                    return "Image dimensions are out of allowed bounds"
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
            return "Evidence file is not a valid image"
        return None

    if ext == ".pdf":
        if not raw.startswith(b"%PDF-"):
            return "Evidence file is not a valid PDF"
        return None

    return "Evidence must be JPG, PNG, WEBP, or PDF"


def _uploads_dir():
    base = current_app.config.get("CHALLENGE_UPLOAD_DIR") or os.path.join(
        current_app.instance_path, "uploads", "challenges"
    )
    os.makedirs(base, exist_ok=True)
    return base


@gamification_bp.get("/gamification/summary")
@require_authenticated_user
def gamification_summary():
    user = g.current_user
    streak = calculate_user_streak(user.id)
    levels_passed = UserLevelProgress.query.filter_by(user_id=user.id, passed=True).count()
    challenges_approved = ChallengeSubmission.query.filter_by(
        user_id=user.id, status="approved"
    ).count()

    awarded_map = {
        ub.badge_id: ub.awarded_at.isoformat() if ub.awarded_at else None
        for ub in UserBadge.query.filter_by(user_id=user.id).all()
    }
    badges = [
        {
            **badge.to_dict(),
            "unlocked": badge.id in awarded_map,
            "awardedAt": awarded_map.get(badge.id),
        }
        for badge in Badge.query.order_by(Badge.id).all()
    ]

    recent_transactions = [
        tx.to_dict()
        for tx in RewardTransaction.query.filter_by(user_id=user.id)
        .order_by(RewardTransaction.created_at.desc(), RewardTransaction.id.desc())
        .limit(10)
        .all()
    ]

    return jsonify({
        "xp": user.xp or 0,
        "ecoCoins": user.eco_coins or 0,
        "streak": streak,
        "levelsPassed": levels_passed,
        "challengesApproved": challenges_approved,
        "unlockedBadgesCount": len(awarded_map),
        "badges": badges,
        "recentTransactions": recent_transactions,
    })


@gamification_bp.get("/gamification/transactions")
@require_authenticated_user
def list_transactions():
    try:
        limit = max(1, min(int(request.args.get("limit", 25)), 100))
    except ValueError:
        limit = 25
    rows = (
        RewardTransaction.query.filter_by(user_id=g.current_user.id)
        .order_by(RewardTransaction.created_at.desc(), RewardTransaction.id.desc())
        .limit(limit)
        .all()
    )
    return jsonify({
        "xp": g.current_user.xp or 0,
        "ecoCoins": g.current_user.eco_coins or 0,
        "transactions": [tx.to_dict() for tx in rows],
    })


@gamification_bp.get("/leaderboard")
@require_authenticated_user
def get_leaderboard():
    period = request.args.get("period", "allTime")
    today = datetime.utcnow().date()
    if period == "weekly":
        period_start = datetime.combine(today - timedelta(days=today.weekday()), time.min)
    elif period == "monthly":
        period_start = datetime.combine(today.replace(day=1), time.min)
    elif period == "allTime":
        period_start = None
    else:
        return jsonify({"error": "Period must be weekly, monthly, or allTime"}), 400

    if period_start is None:
        rows = (
            User.query.filter_by(is_active=True)
            .order_by(desc(User.xp), desc(User.eco_coins), User.name)
            .limit(50)
            .all()
        )
        entries = [
            {
                "rank": idx + 1,
                "id": u.id,
                "name": u.name,
                "xp": u.xp or 0,
                "ecoCoins": u.eco_coins or 0,
                "isCurrentUser": u.id == g.current_user.id,
            }
            for idx, u in enumerate(rows)
        ]
    else:
        quiz_sub = (
            db.session.query(
                QuizAttempt.user_id.label("uid"),
                func.coalesce(func.sum(QuizAttempt.xp_earned), 0).label("q_xp"),
            )
            .filter(QuizAttempt.created_at >= period_start)
            .group_by(QuizAttempt.user_id)
            .subquery()
        )
        mission_sub = (
            db.session.query(
                MissionCompletion.user_id.label("uid"),
                func.coalesce(func.sum(MissionCompletion.points_earned), 0).label("m_xp"),
            )
            .filter(MissionCompletion.completed_at >= period_start)
            .group_by(MissionCompletion.user_id)
            .subquery()
        )
        challenge_sub = (
            db.session.query(
                ChallengeSubmission.user_id.label("uid"),
                func.coalesce(func.sum(ChallengeSubmission.xp_awarded), 0).label("c_xp"),
            )
            .filter(
                and_(
                    ChallengeSubmission.status == "approved",
                    ChallengeSubmission.reviewed_at >= period_start,
                )
            )
            .group_by(ChallengeSubmission.user_id)
            .subquery()
        )
        total_expr = (
            func.coalesce(quiz_sub.c.q_xp, 0)
            + func.coalesce(mission_sub.c.m_xp, 0)
            + func.coalesce(challenge_sub.c.c_xp, 0)
        ).label("period_xp")

        rows = (
            db.session.query(User.id, User.name, User.eco_coins, total_expr)
            .outerjoin(quiz_sub, quiz_sub.c.uid == User.id)
            .outerjoin(mission_sub, mission_sub.c.uid == User.id)
            .outerjoin(challenge_sub, challenge_sub.c.uid == User.id)
            .filter(User.is_active.is_(True))
            .order_by(desc("period_xp"), User.name)
            .limit(50)
            .all()
        )
        entries = [
            {
                "rank": idx + 1,
                "id": r.id,
                "name": r.name,
                "xp": int(r.period_xp or 0),
                "ecoCoins": r.eco_coins or 0,
                "isCurrentUser": r.id == g.current_user.id,
            }
            for idx, r in enumerate(rows)
        ]

    return jsonify({"period": period, "entries": entries})


@gamification_bp.get("/challenges")
@require_authenticated_user
def list_challenges():
    challenges = Challenge.query.filter_by(active=True).order_by(Challenge.code).all()
    submissions = (
        ChallengeSubmission.query.filter_by(user_id=g.current_user.id)
        .order_by(ChallengeSubmission.created_at.desc())
        .all()
    )
    latest_by_challenge = {}
    for sub in submissions:
        if sub.challenge_id not in latest_by_challenge:
            latest_by_challenge[sub.challenge_id] = sub

    result = []
    for ch in challenges:
        sub = latest_by_challenge.get(ch.id)
        result.append({
            **ch.to_dict(),
            "submission": {
                "id": sub.id,
                "status": sub.status,
                "reflection": sub.reflection,
                "feedback": sub.feedback or "",
                "evidenceName": sub.evidence_original_name or "",
                "submittedAt": sub.created_at.isoformat() if sub.created_at else None,
            } if sub else None,
        })
    return jsonify({"challenges": result})


@gamification_bp.post("/challenges/<int:challenge_id>/submit")
@require_authenticated_user
def submit_challenge(challenge_id):
    challenge = Challenge.query.filter_by(id=challenge_id, active=True).first()
    if not challenge:
        return jsonify({"error": "Challenge not found"}), 404

    if request.content_type and "multipart/form-data" in request.content_type:
        reflection = request.form.get("reflection", "")
        uploaded = request.files.get("evidence")
    else:
        data = request.get_json(silent=True) or {}
        reflection = data.get("reflection", "")
        uploaded = None

    if not isinstance(reflection, str) or not 10 <= len(reflection.strip()) <= 500:
        return jsonify({"error": "Reflection must be between 10 and 500 characters"}), 400

    existing_pending_or_approved = ChallengeSubmission.query.filter(
        ChallengeSubmission.challenge_id == challenge.id,
        ChallengeSubmission.user_id == g.current_user.id,
        ChallengeSubmission.status.in_(("pending", "approved")),
    ).first()
    if existing_pending_or_approved:
        return jsonify({"error": "You already have a pending or approved submission for this challenge"}), 409

    evidence_filename = None
    evidence_original_name = None
    if uploaded and uploaded.filename:
        ext = os.path.splitext(uploaded.filename)[1].lower()
        if ext not in ALLOWED_EVIDENCE_EXTS:
            return jsonify({"error": "Evidence must be JPG, PNG, WEBP, or PDF"}), 400
        raw = uploaded.read(MAX_EVIDENCE_BYTES + 1)
        if len(raw) > MAX_EVIDENCE_BYTES:
            return jsonify({"error": "Evidence file must be 2 MB or smaller"}), 400
        validation_error = _validate_evidence_payload(ext, raw)
        if validation_error:
            return jsonify({"error": validation_error}), 400
        safe_name = f"{uuid.uuid4().hex}{ext}"
        dest = os.path.join(_uploads_dir(), safe_name)
        with open(dest, "wb") as handle:
            handle.write(raw)
        evidence_filename = safe_name
        evidence_original_name = os.path.basename(uploaded.filename)[:180]

    sub = ChallengeSubmission(
        challenge_id=challenge.id,
        user_id=g.current_user.id,
        reflection=reflection.strip(),
        evidence_filename=evidence_filename,
        evidence_original_name=evidence_original_name,
        status="pending",
    )
    db.session.add(sub)
    db.session.commit()
    return jsonify({
        "message": "Challenge submitted for review",
        "submission": {
            "id": sub.id,
            "status": sub.status,
            "reflection": sub.reflection,
            "evidenceName": sub.evidence_original_name or "",
        },
    }), 201


@gamification_bp.get("/admin/challenges")
@require_authenticated_user
def admin_list_challenges():
    if g.current_user.role != "admin":
        return jsonify({"error": "Admin access required"}), 403

    submissions = (
        ChallengeSubmission.query.options(
            joinedload(ChallengeSubmission.user),
            joinedload(ChallengeSubmission.challenge),
        )
        .order_by(ChallengeSubmission.created_at.desc())
        .all()
    )
    return jsonify({
        "submissions": [
            {
                "id": sub.id,
                "challengeId": sub.challenge_id,
                "challengeTitle": sub.challenge.title if sub.challenge else "",
                "categorySlug": sub.challenge.category_slug if sub.challenge else "",
                "xpReward": sub.challenge.xp_reward if sub.challenge else 0,
                "coinReward": sub.challenge.coin_reward if sub.challenge else 0,
                "userId": sub.user_id,
                "userName": sub.user.name if sub.user else "",
                "userEmail": sub.user.email if sub.user else "",
                "reflection": sub.reflection,
                "evidenceName": sub.evidence_original_name or "",
                "status": sub.status,
                "feedback": sub.feedback or "",
                "submittedAt": sub.created_at.isoformat() if sub.created_at else None,
            }
            for sub in submissions
        ]
    })


@gamification_bp.patch("/admin/challenges/<int:submission_id>")
@require_authenticated_user
def admin_review_challenge(submission_id):
    if g.current_user.role != "admin":
        return jsonify({"error": "Admin access required"}), 403

    sub = db.session.get(ChallengeSubmission, submission_id)
    if not sub:
        return jsonify({"error": "Submission not found"}), 404

    data = request.get_json(silent=True) or {}
    action = data.get("action")
    feedback = data.get("feedback", "")
    if action not in ("approve", "reject"):
        return jsonify({"error": "Action must be approve or reject"}), 400
    if not isinstance(feedback, str) or len(feedback.strip()) > 500:
        return jsonify({"error": "Feedback must be 500 characters or fewer"}), 400

    if sub.status == "approved":
        return jsonify({"error": "This submission was already approved"}), 409

    sub.reviewed_by = g.current_user.id
    sub.reviewed_at = datetime.utcnow()
    sub.feedback = feedback.strip()

    new_badges = []
    if action == "approve":
        sub.status = "approved"
        xp_rew = sub.challenge.xp_reward if sub.challenge else 50
        coin_rew = sub.challenge.coin_reward if sub.challenge else 20
        sub.xp_awarded = xp_rew
        sub.coins_awarded = coin_rew
        ch_title = sub.challenge.title if sub.challenge else f"Challenge #{sub.challenge_id}"
        award_xp_and_coins(
            sub.user,
            xp_rew,
            coin_rew,
            source_type="challenge",
            source_id=sub.id,
            description=f"Approved challenge: {ch_title}",
        )
        db.session.flush()
        new_badges = evaluate_and_award_badges(sub.user)
    else:
        sub.status = "rejected"

    db.session.commit()
    return jsonify({
        "message": f"Submission {sub.status}",
        "status": sub.status,
        "xpAwarded": sub.xp_awarded,
        "coinsAwarded": sub.coins_awarded,
        "newBadges": new_badges,
    })
