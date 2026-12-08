from datetime import datetime
import hashlib
import json
import random

from flask import Blueprint, g, jsonify, request
from sqlalchemy.orm import joinedload

from auth_helpers import require_authenticated_user
from gamification_models import EcoFactTip
from gamification_service import (
    award_xp_and_coins,
    calculate_user_streak,
    evaluate_and_award_badges,
)
from models import db
from quiz_models import (
    Category,
    Level,
    QuizAttempt,
    QuizQuestion,
    QuizQuestionResult,
    QuizSession,
    UserLevelProgress,
)

quiz_bp = Blueprint("quiz", __name__)

POINTS_PER_CORRECT = 10

CATEGORY_ECO_FACTS = {
    "waste-management": [
        "Composting kitchen scraps diverts up to 40% of household waste from methane-producing landfills.",
        "Segregating wet and dry waste at home doubles the recovery rate of clean paper, glass, and metals.",
    ],
    "climate-change": [
        "Switching short trips under 2 km from a car to walking or cycling cuts per-trip tailpipe emissions to zero.",
        "Preventing food waste reduces landfill methane, a greenhouse gas over 25 times stronger than CO2 over 100 years.",
    ],
    "water-conservation": [
        "Turning off the tap while brushing saves roughly 6 to 8 liters of clean water per minute.",
        "Low-flow faucet aerators reduce tap water flow by 30% to 50% without lowering perceived water pressure.",
    ],
    "energy-saving": [
        "LED bulbs use up to 80% less electricity and last several times longer than traditional incandescent bulbs.",
        "Setting air conditioners to 24°C instead of 18°C can cut cooling electricity consumption by over 30%.",
    ],
    "air-quality": [
        "Urban tree canopies trap fine dust particles on leaves and cool streets by shading asphalt surfaces.",
        "Switching off vehicle engines at red lights longer than 30 seconds cuts idle fuel burn and local NOx emissions.",
    ],
    "biodiversity": [
        "More than 75% of flowering plants and many food crops depend on bees and other animal pollinators.",
        "Native trees support far more local birds and beneficial insects while needing less water than exotic species.",
    ],
    "sustainable-lifestyle": [
        "A single sturdy cloth shopping bag can replace hundreds of single-use plastic bags over its lifetime.",
        "Buying seasonal local produce reduces cold-storage and long-distance freight emissions.",
    ],
    "pollution-control": [
        "Used household batteries contain heavy metals and must go to e-waste collection points rather than regular bins.",
        "Microplastics are plastic fragments smaller than 5 mm that can pass through waterways into aquatic food chains.",
    ],
    "green-mobility": [
        "A single full city bus can take 30 to 40 solo cars off the road, slashing per-passenger fuel use and congestion.",
        "Trip chaining—combining errands into one route—avoids repeated cold-start fuel consumption.",
    ],
    "circular-economy": [
        "Recycling aluminum cans uses around 95% less energy than refining new aluminum from raw bauxite ore.",
        "Repairing electronics extends device life and cuts toxic e-waste and rare-metal mining demand.",
    ],
    "daily-quiz": [
        "Consistent small daily eco habits—like carrying a cloth bag and saving standby power—compound into huge yearly savings.",
        "Solar panels can generate clean electricity for 25+ years with minimal maintenance.",
    ],
    "general": [
        "Solar panels can generate clean electricity for 25+ years with minimal maintenance.",
        "Recycling aluminum saves up to 95% of energy compared to producing new metal from ore.",
    ],
}


ECO_FACTS = {
    "waste-management": "Composting organic kitchen scraps can divert up to 30% of household waste away from methane-emitting landfills.",
    "climate-change": "Replacing a single 5 km car commute with cycling saves roughly 1 kg of CO2 emissions per trip.",
    "water-conservation": "Fixing a dripping tap that leaks once per second can save over 10,000 liters of freshwater a year.",
    "energy-saving": "LED bulbs use up to 80% less electricity and last up to 25 times longer than traditional incandescent bulbs.",
    "air-quality": "Indoor plants and proper cross-ventilation paired with clean cooking fuels significantly lower fine particulate exposure.",
    "biodiversity": "Native trees and wildflowers support up to 10x more local pollinators than non-native ornamental lawns.",
    "sustainable-lifestyle": "Carrying a reusable bottle and cloth bag avoids hundreds of single-use plastics per person every year.",
    "pollution-control": "Microplastics from degraded packaging can persist in rivers and soil ecosystems for centuries.",
    "green-mobility": "A full city bus can take 40 or more single-occupancy cars off urban roads during peak hours.",
    "circular-economy": "Extending a smartphone's lifespan by just one extra year cuts its lifetime carbon footprint by nearly a third.",
    "daily-quiz": "Small daily sustainability actions compound: saving 5 liters of water daily saves nearly 2,000 liters in a year!",
}


def _get_eco_fact(category):
    db_fact = (
        EcoFactTip.query.filter_by(kind="fact", category=category, active=True)
        .order_by(EcoFactTip.id.desc())
        .first()
    )
    if db_fact:
        return db_fact.content
    return ECO_FACTS.get(
        category,
        "Every eco-friendly habit — from sorting waste to saving power — helps protect ecosystems and lower emissions.",
    )


def _build_breakdown(questions, answers):
    return [
        {
            "questionId": q.id,
            "question": q.question,
            "selected": answers.get(str(q.id)),
            "correctOption": q.correct_option,
            "isCorrect": isinstance(answers.get(str(q.id)), str)
            and answers.get(str(q.id)).strip().lower() == q.correct_option,
            "explanation": q.explanation or "",
        }
        for q in questions
    ]


def _ensure_level_one_unlocked(user_id):
    """Ensure Level 1 is unlocked by default for a user if levels are seeded."""
    level_one = Level.query.filter_by(level_number=1).first()
    if not level_one:
        return None
    progress = UserLevelProgress.query.filter_by(user_id=user_id, level_id=level_one.id).first()
    if not progress:
        progress = UserLevelProgress(
            user_id=user_id,
            level_id=level_one.id,
            unlocked=True,
            unlocked_at=datetime.utcnow(),
        )
        db.session.add(progress)
        db.session.commit()
    elif not progress.unlocked:
        progress.unlocked = True
        progress.unlocked_at = progress.unlocked_at or datetime.utcnow()
        db.session.commit()
    return level_one


def _hydrate_questions(question_ids):
    if not question_ids:
        return []
    rows = (
        QuizQuestion.query.options(joinedload(QuizQuestion.answer_options))
        .filter(QuizQuestion.id.in_(question_ids))
        .all()
    )
    by_id = {q.id: q for q in rows}
    return [by_id[qid].to_dict() for qid in question_ids if qid in by_id]


def _score_and_complete(user, questions, answers, category, level=None, is_daily=False, session=None):
    """Unified scoring service linking quiz results to XP, Eco Coins, level unlock, and badges."""
    total = len(questions)
    correct = sum(
        1
        for q in questions
        if isinstance(answers.get(str(q.id)), str)
        and answers.get(str(q.id)).strip().lower() == q.correct_option
    )
    score_percentage = round((correct / total) * 100) if total else 0
    pass_threshold = level.pass_percentage if level else 60
    passed = score_percentage >= pass_threshold

    xp_earned = sum(
        (q.difficulty_weight or 10)
        for q in questions
        if isinstance(answers.get(str(q.id)), str)
        and answers.get(str(q.id)).strip().lower() == q.correct_option
    )
    coins_earned = correct * 2

    unlocked_next_level = None
    if level is not None:
        progress = UserLevelProgress.query.filter_by(user_id=user.id, level_id=level.id).first()
        if not progress:
            progress = UserLevelProgress(
                user_id=user.id,
                level_id=level.id,
                unlocked=True,
                unlocked_at=datetime.utcnow(),
            )
            db.session.add(progress)
        first_time_pass = passed and not progress.passed
        progress.attempts_count = (progress.attempts_count or 0) + 1
        progress.best_score = max(progress.best_score or 0, score_percentage)
        if passed:
            progress.passed = True
            progress.passed_at = progress.passed_at or datetime.utcnow()
            if first_time_pass:
                xp_earned += level.xp_reward
                coins_earned += level.coin_reward

            next_level = Level.query.filter_by(level_number=level.level_number + 1).first()
            if next_level:
                next_prog = UserLevelProgress.query.filter_by(
                    user_id=user.id, level_id=next_level.id
                ).first()
                if not next_prog:
                    next_prog = UserLevelProgress(
                        user_id=user.id,
                        level_id=next_level.id,
                        unlocked=True,
                        unlocked_at=datetime.utcnow(),
                    )
                    db.session.add(next_prog)
                    unlocked_next_level = next_level.level_number
                elif not next_prog.unlocked:
                    next_prog.unlocked = True
                    next_prog.unlocked_at = datetime.utcnow()
                    unlocked_next_level = next_level.level_number

    if is_daily and passed:
        xp_earned += 30
        coins_earned += 10

    attempt = QuizAttempt(
        user_id=user.id,
        level_id=level.id if level else None,
        session_id=session.id if session else None,
        category=category,
        total=total,
        correct=correct,
        score_percentage=score_percentage,
        passed=passed,
        is_daily=is_daily,
        points_earned=correct * POINTS_PER_CORRECT,
        xp_earned=xp_earned,
        coins_earned=coins_earned,
    )
    db.session.add(attempt)
    db.session.flush()
    for q in questions:
        chosen = answers.get(str(q.id))
        is_right = isinstance(chosen, str) and chosen.strip().lower() == q.correct_option
        db.session.add(QuizQuestionResult(
            attempt_id=attempt.id,
            question_id=q.id,
            user_id=user.id,
            is_correct=is_right,
        ))
    if session is not None:
        session.answers_json = json.dumps(answers)
        session.status = "completed"

    tx_source = "daily_quiz" if is_daily else "quiz"
    tx_desc = (
        "Completed Daily Eco Quiz"
        if is_daily
        else (f"Level {level.level_number}: {level.title}" if level else f"Completed {category} quiz")
    )
    award_xp_and_coins(
        user,
        xp_earned,
        coins_earned,
        source_type=tx_source,
        source_id=attempt.id,
        description=tx_desc,
    )
    db.session.flush()
    new_badges = evaluate_and_award_badges(user, attempt=attempt)
    db.session.commit()

    breakdown = _build_breakdown(questions, answers)
    facts = CATEGORY_ECO_FACTS.get(category) or CATEGORY_ECO_FACTS["general"]
    db_fact = (
        EcoFactTip.query.filter_by(kind="fact", category=category, active=True)
        .order_by(EcoFactTip.id.desc())
        .first()
    )
    eco_fact = db_fact.content if db_fact else facts[attempt.id % len(facts)]

    return {
        "attemptId": attempt.id,
        "category": category,
        "ecoFact": eco_fact,
        "ecoFacts": facts,
        "correct": correct,
        "total": total,
        "points": attempt.points_earned,
        "scorePercentage": score_percentage,
        "passed": passed,
        "xpEarned": xp_earned,
        "coinsEarned": coins_earned,
        "totalXp": user.xp or 0,
        "totalEcoCoins": user.eco_coins or 0,
        "streak": calculate_user_streak(user.id),
        "unlockedNextLevel": unlocked_next_level,
        "newBadges": new_badges,
        "breakdown": breakdown,
    }


@quiz_bp.get("/quiz/questions")
def get_questions():
    category = request.args.get("category")
    try:
        limit = max(1, min(int(request.args.get("limit", 10)), 20))
    except ValueError:
        limit = 10

    query = QuizQuestion.query.options(joinedload(QuizQuestion.answer_options))
    if category:
        query = query.filter_by(category=category.strip())

    questions = query.all()
    random.shuffle(questions)
    return jsonify([q.to_dict() for q in questions[:limit]])


@quiz_bp.post("/quiz/submit")
@require_authenticated_user
def submit_quiz():
    user = g.current_user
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

    category = str(data.get("category") or "general").strip()[:60] or "general"
    result = _score_and_complete(user, questions, answers, category=category)
    return jsonify({
        "correct": result["correct"],
        "total": result["total"],
        "points": result["points"],
    })


@quiz_bp.get("/quiz/categories")
def list_categories():
    categories = Category.query.order_by(Category.id).all()
    return jsonify({"categories": [c.to_dict() for c in categories]})


@quiz_bp.get("/quiz/levels")
@require_authenticated_user
def list_levels():
    user = g.current_user
    _ensure_level_one_unlocked(user.id)

    category_slug = request.args.get("category", "").strip()
    query = Level.query.options(joinedload(Level.category)).order_by(Level.level_number)
    if category_slug:
        cat = Category.query.filter_by(slug=category_slug).first()
        if not cat:
            return jsonify({"error": "Category not found"}), 404
        query = query.filter(Level.category_id == cat.id)

    levels = query.all()
    progress_rows = {
        p.level_id: p
        for p in UserLevelProgress.query.filter_by(user_id=user.id).all()
    }
    return jsonify({
        "levels": [
            {
                **lv.to_dict(),
                "unlocked": bool(progress_rows.get(lv.id) and progress_rows[lv.id].unlocked) or lv.level_number == 1,
                "passed": bool(progress_rows.get(lv.id) and progress_rows[lv.id].passed),
                "bestScore": progress_rows[lv.id].best_score if lv.id in progress_rows else 0,
                "attemptsCount": progress_rows[lv.id].attempts_count if lv.id in progress_rows else 0,
            }
            for lv in levels
        ]
    })


@quiz_bp.post("/quiz/levels/<int:level_id>/start")
@require_authenticated_user
def start_level_quiz(level_id):
    user = g.current_user
    _ensure_level_one_unlocked(user.id)

    level = db.session.get(Level, level_id)
    if not level:
        return jsonify({"error": "Level not found"}), 404

    progress = UserLevelProgress.query.filter_by(user_id=user.id, level_id=level.id).first()
    if level.level_number != 1 and (not progress or not progress.unlocked):
        return jsonify({"error": "Pass the previous level with at least 60% to unlock this level"}), 403

    existing = QuizSession.query.filter_by(
        user_id=user.id, level_id=level.id, status="in_progress"
    ).first()
    if existing:
        q_ids = json.loads(existing.question_ids_json)
        return jsonify({
            "sessionId": existing.id,
            "resumed": True,
            "level": level.to_dict(),
            "isDaily": False,
            "currentIndex": existing.current_index,
            "answers": json.loads(existing.answers_json or "{}"),
            "questions": _hydrate_questions(q_ids),
        })

    questions = QuizQuestion.query.filter_by(level_id=level.id).all()
    if not questions:
        return jsonify({"error": "No questions seeded for this level"}), 404

    random.shuffle(questions)
    selected = questions[:10]
    q_ids = [q.id for q in selected]

    session = QuizSession(
        user_id=user.id,
        level_id=level.id,
        category=level.category.slug if level.category else "general",
        is_daily=False,
        question_ids_json=json.dumps(q_ids),
        answers_json="{}",
        current_index=0,
        status="in_progress",
    )
    db.session.add(session)
    db.session.commit()

    return jsonify({
        "sessionId": session.id,
        "resumed": False,
        "level": level.to_dict(),
        "isDaily": False,
        "currentIndex": 0,
        "answers": {},
        "questions": _hydrate_questions(q_ids),
    }), 201


@quiz_bp.post("/quiz/daily/start")
@quiz_bp.get("/quiz/daily")
@require_authenticated_user
def start_or_get_daily_quiz():
    user = g.current_user
    today_iso = datetime.utcnow().date().isoformat()

    completed = QuizAttempt.query.filter_by(
        user_id=user.id, is_daily=True
    ).order_by(QuizAttempt.created_at.desc()).first()
    if completed and completed.created_at and completed.created_at.date().isoformat() == today_iso:
        return jsonify({
            "alreadyCompleted": True,
            "today": today_iso,
            "attempt": {
                "correct": completed.correct,
                "total": completed.total,
                "scorePercentage": completed.score_percentage,
                "xpEarned": completed.xp_earned,
                "coinsEarned": completed.coins_earned,
            },
        })

    existing = QuizSession.query.filter_by(
        user_id=user.id, is_daily=True, daily_date=today_iso, status="in_progress"
    ).first()
    if existing:
        q_ids = json.loads(existing.question_ids_json)
        return jsonify({
            "alreadyCompleted": False,
            "today": today_iso,
            "sessionId": existing.id,
            "resumed": True,
            "isDaily": True,
            "currentIndex": existing.current_index,
            "answers": json.loads(existing.answers_json or "{}"),
            "questions": _hydrate_questions(q_ids),
        })

    all_ids = [
        row[0]
        for row in db.session.query(QuizQuestion.id).order_by(QuizQuestion.id).all()
    ]
    if not all_ids:
        return jsonify({"error": "No questions available. Run seed_quiz.py first."}), 404

    seed_hex = hashlib.sha256(f"{user.id}:{today_iso}".encode("utf-8")).hexdigest()
    rng = random.Random(int(seed_hex, 16))
    chosen_ids = rng.sample(all_ids, min(10, len(all_ids)))

    session = QuizSession(
        user_id=user.id,
        level_id=None,
        category="daily-quiz",
        is_daily=True,
        daily_date=today_iso,
        question_ids_json=json.dumps(chosen_ids),
        answers_json="{}",
        current_index=0,
        status="in_progress",
    )
    db.session.add(session)
    db.session.commit()

    return jsonify({
        "alreadyCompleted": False,
        "today": today_iso,
        "sessionId": session.id,
        "resumed": False,
        "isDaily": True,
        "currentIndex": 0,
        "answers": {},
        "questions": _hydrate_questions(chosen_ids),
    }), 201


@quiz_bp.get("/quiz/sessions/active")
@require_authenticated_user
def get_active_session():
    session = (
        QuizSession.query.filter_by(user_id=g.current_user.id, status="in_progress")
        .order_by(QuizSession.updated_at.desc())
        .first()
    )
    if not session:
        return jsonify({"session": None})

    q_ids = json.loads(session.question_ids_json)
    return jsonify({
        "session": {
            "sessionId": session.id,
            "level": session.level.to_dict() if session.level else None,
            "isDaily": session.is_daily,
            "category": session.category,
            "currentIndex": session.current_index,
            "answers": json.loads(session.answers_json or "{}"),
            "questions": _hydrate_questions(q_ids),
        }
    })


@quiz_bp.patch("/quiz/sessions/<int:session_id>")
@require_authenticated_user
def save_quiz_progress(session_id):
    session = QuizSession.query.filter_by(
        id=session_id, user_id=g.current_user.id, status="in_progress"
    ).first()
    if not session:
        return jsonify({"error": "Active quiz session not found"}), 404

    data = request.get_json(silent=True) or {}
    q_ids = json.loads(session.question_ids_json)
    if "currentIndex" in data:
        idx = data["currentIndex"]
        if isinstance(idx, bool) or not isinstance(idx, int) or not 0 <= idx < max(1, len(q_ids)):
            return jsonify({"error": "Invalid currentIndex"}), 400
        session.current_index = idx
    if "answers" in data:
        if not isinstance(data["answers"], dict):
            return jsonify({"error": "answers must be an object"}), 400
        session.answers_json = json.dumps(data["answers"])

    db.session.commit()
    return jsonify({
        "sessionId": session.id,
        "currentIndex": session.current_index,
        "answers": json.loads(session.answers_json or "{}"),
    })


@quiz_bp.post("/quiz/sessions/<int:session_id>/submit")
@require_authenticated_user
def submit_quiz_session(session_id):
    session = QuizSession.query.filter_by(
        id=session_id, user_id=g.current_user.id
    ).first()
    if not session:
        return jsonify({"error": "Quiz session not found"}), 404
    if session.status == "completed":
        return jsonify({"error": "This quiz session was already submitted"}), 409

    data = request.get_json(silent=True) or {}
    answers = data.get("answers")
    if answers is None:
        answers = json.loads(session.answers_json or "{}")
    if not isinstance(answers, dict) or not answers:
        return jsonify({"error": "No answers submitted"}), 400

    q_ids = json.loads(session.question_ids_json)
    rows = QuizQuestion.query.filter(QuizQuestion.id.in_(q_ids)).all()
    by_id = {q.id: q for q in rows}
    ordered_questions = [by_id[qid] for qid in q_ids if qid in by_id]

    result = _score_and_complete(
        g.current_user,
        ordered_questions,
        answers,
        category=session.category,
        level=session.level,
        is_daily=session.is_daily,
        session=session,
    )
    return jsonify(result)


@quiz_bp.get("/quiz/history")
@require_authenticated_user
def get_quiz_history():
    attempts = (
        QuizAttempt.query.filter_by(user_id=g.current_user.id)
        .order_by(QuizAttempt.created_at.desc(), QuizAttempt.id.desc())
        .limit(50)
        .all()
    )
    category_names = {c.slug: c.name for c in Category.query.all()}
    level_ids = {a.level_id for a in attempts if a.level_id}
    levels_by_id = (
        {lv.id: lv for lv in Level.query.filter(Level.id.in_(level_ids)).all()}
        if level_ids
        else {}
    )

    items = []
    for a in attempts:
        lv = levels_by_id.get(a.level_id)
        items.append({
            "attemptId": a.id,
            "levelId": a.level_id,
            "levelNumber": lv.level_number if lv else None,
            "levelTitle": lv.title if lv else ("Daily Eco Quiz" if a.is_daily else "Quick Quiz"),
            "category": a.category,
            "categoryName": category_names.get(a.category, a.category.replace("-", " ").title()),
            "total": a.total,
            "correct": a.correct,
            "scorePercentage": a.score_percentage,
            "passed": bool(a.passed),
            "isDaily": bool(a.is_daily),
            "xpEarned": a.xp_earned,
            "coinsEarned": a.coins_earned,
            "createdAt": a.created_at.isoformat() if a.created_at else None,
        })
    return jsonify({"attempts": items})


@quiz_bp.get("/quiz/attempts/<int:attempt_id>")
@require_authenticated_user
def get_quiz_attempt_detail(attempt_id):
    attempt = QuizAttempt.query.filter_by(
        id=attempt_id, user_id=g.current_user.id
    ).first()
    if not attempt:
        return jsonify({"error": "Quiz attempt not found"}), 404

    level = db.session.get(Level, attempt.level_id) if attempt.level_id else None
    category_obj = Category.query.filter_by(slug=attempt.category).first()

    breakdown = []
    if attempt.session_id:
        session = db.session.get(QuizSession, attempt.session_id)
        if session:
            q_ids = json.loads(session.question_ids_json or "[]")
            answers = json.loads(session.answers_json or "{}")
            rows = QuizQuestion.query.filter(QuizQuestion.id.in_(q_ids)).all() if q_ids else []
            by_id = {q.id: q for q in rows}
            ordered = [by_id[qid] for qid in q_ids if qid in by_id]
            breakdown = _build_breakdown(ordered, answers)

    return jsonify({
        "attemptId": attempt.id,
        "levelId": attempt.level_id,
        "levelNumber": level.level_number if level else None,
        "levelTitle": level.title if level else ("Daily Eco Quiz" if attempt.is_daily else "Quick Quiz"),
        "category": attempt.category,
        "categoryName": category_obj.name if category_obj else attempt.category.replace("-", " ").title(),
        "total": attempt.total,
        "correct": attempt.correct,
        "scorePercentage": attempt.score_percentage,
        "passed": bool(attempt.passed),
        "isDaily": bool(attempt.is_daily),
        "xpEarned": attempt.xp_earned,
        "coinsEarned": attempt.coins_earned,
        "ecoFact": _get_eco_fact(attempt.category),
        "createdAt": attempt.created_at.isoformat() if attempt.created_at else None,
        "breakdown": breakdown,
    })
