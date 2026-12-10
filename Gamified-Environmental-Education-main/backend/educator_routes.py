import json

from flask import Blueprint, g, jsonify, request
from sqlalchemy import case, func
from sqlalchemy.orm import joinedload

from admin_routes import require_educator_user
from auth_helpers import require_authenticated_user
from gamification_models import ChallengeSubmission, CustomGame
from gamification_service import (
    award_xp_and_coins,
    calculate_user_streak,
    evaluate_and_award_badges,
)
from models import Mission, MissionCompletion, User, db
from quiz_models import QuizAttempt, UserLevelProgress

educator_bp = Blueprint("educator", __name__)

ALLOWED_GAME_TYPES = {"quiz", "word_puzzle", "drag_and_drop"}


def _validate_custom_game_config(game_type, config):
    if game_type not in ALLOWED_GAME_TYPES:
        return None, "gameType must be quiz, word_puzzle, or drag_and_drop"
    if not isinstance(config, dict):
        return None, "config must be an object"

    if game_type == "quiz":
        raw_qs = config.get("questions")
        if not isinstance(raw_qs, list) or not raw_qs:
            return None, "Quiz games require at least one question"
        cleaned = []
        for idx, q in enumerate(raw_qs):
            if not isinstance(q, dict):
                return None, f"Question {idx + 1} must be an object"
            prompt = str(q.get("prompt") or "").strip()
            options = q.get("options")
            if not prompt or not isinstance(options, list) or len(options) < 2 or len(options) > 4:
                return None, f"Question {idx + 1} needs a prompt and 2 to 4 options"
            clean_opts = [str(opt).strip() for opt in options]
            if any(not opt for opt in clean_opts):
                return None, f"Question {idx + 1} options cannot be empty"
            try:
                correct_idx = int(q.get("correctIndex", 0))
            except (TypeError, ValueError):
                return None, f"Question {idx + 1} has an invalid correctIndex"
            if not 0 <= correct_idx < len(clean_opts):
                return None, f"Question {idx + 1} correctIndex is out of range"
            cleaned.append({"prompt": prompt[:300], "options": [o[:150] for o in clean_opts], "correctIndex": correct_idx})
        return {"questions": cleaned}, None

    if game_type == "word_puzzle":
        raw_words = config.get("words")
        if not isinstance(raw_words, list) or not raw_words:
            return None, "Word puzzles require at least one word entry"
        cleaned = []
        for idx, item in enumerate(raw_words):
            if not isinstance(item, dict):
                return None, f"Word entry {idx + 1} must be an object"
            word = str(item.get("word") or "").strip().upper()
            clue = str(item.get("clue") or "").strip()
            fact = str(item.get("fact") or "").strip()
            if not word or not clue:
                return None, f"Word entry {idx + 1} needs a word and clue"
            cleaned.append({"word": word[:40], "clue": clue[:240], "fact": fact[:300]})
        return {"words": cleaned}, None

    # drag_and_drop
    raw_bins = config.get("bins")
    raw_items = config.get("items")
    if not isinstance(raw_bins, list) or len(raw_bins) < 2:
        return None, "Drag-and-drop games require at least 2 bins"
    clean_bins = [str(b).strip()[:60] for b in raw_bins if str(b).strip()]
    if len(clean_bins) < 2:
        return None, "Drag-and-drop bins cannot be empty"
    if not isinstance(raw_items, list) or not raw_items:
        return None, "Drag-and-drop games require at least one item"
    bin_lookup = {b.lower(): b for b in clean_bins}
    clean_items = []
    for idx, item in enumerate(raw_items):
        if not isinstance(item, dict):
            return None, f"Item {idx + 1} must be an object"
        name = str(item.get("name") or "").strip()[:100]
        target_bin = str(item.get("bin") or "").strip()
        if not name or target_bin.lower() not in bin_lookup:
            return None, f"Item {idx + 1} must have a name and match one of the configured bins"
        clean_items.append({"name": name, "bin": bin_lookup[target_bin.lower()]})
    return {"bins": clean_bins, "items": clean_items}, None


def _build_student_progress_rows(class_filter=None, school_filter=None):
    students_q = User.query.filter_by(role="user").order_by(User.name)
    if class_filter is not None:
        if class_filter == "Unassigned":
            students_q = students_q.filter(
                (User.class_name.is_(None)) | (func.trim(User.class_name) == "")
            )
        elif class_filter:
            students_q = students_q.filter(User.class_name == class_filter)
    if school_filter:
        students_q = students_q.filter(User.school == school_filter)

    students = students_q.all()
    if not students:
        return []

    quiz_stats = {
        row.user_id: row
        for row in db.session.query(
            QuizAttempt.user_id,
            func.count(QuizAttempt.id).label("attempts"),
            func.coalesce(func.avg(QuizAttempt.score_percentage), 0).label("avg_score"),
            func.coalesce(func.sum(case((QuizAttempt.passed.is_(True), 1), else_=0)), 0).label("passed"),
        )
        .group_by(QuizAttempt.user_id)
        .all()
    }
    levels_map = dict(
        db.session.query(UserLevelProgress.user_id, func.count(UserLevelProgress.id))
        .filter_by(passed=True)
        .group_by(UserLevelProgress.user_id)
        .all()
    )
    missions_map = dict(
        db.session.query(MissionCompletion.user_id, func.count(MissionCompletion.id))
        .group_by(MissionCompletion.user_id)
        .all()
    )
    challenges_map = dict(
        db.session.query(ChallengeSubmission.user_id, func.count(ChallengeSubmission.id))
        .filter_by(status="approved")
        .group_by(ChallengeSubmission.user_id)
        .all()
    )

    rows = []
    for stu in students:
        q_row = quiz_stats.get(stu.id)
        q_attempts = int(q_row.attempts) if q_row else 0
        q_passed = int(q_row.passed) if q_row else 0
        avg_score = round(float(q_row.avg_score), 1) if q_row else 0.0
        rows.append({
            "id": stu.id,
            "name": stu.name,
            "email": stu.email,
            "className": (stu.class_name or "").strip() or "Unassigned",
            "school": (stu.school or "").strip(),
            "isActive": bool(stu.is_active),
            "xp": stu.xp or 0,
            "ecoCoins": stu.eco_coins or 0,
            "levelsPassed": int(levels_map.get(stu.id, 0)),
            "missionsCompleted": int(missions_map.get(stu.id, 0)),
            "challengesApproved": int(challenges_map.get(stu.id, 0)),
            "quizAttempts": q_attempts,
            "quizPassed": q_passed,
            "avgScore": avg_score,
            "streak": calculate_user_streak(stu.id),
        })
    return rows


# --- CLASS & TEACHER DASHBOARD ---


@educator_bp.get("/admin/class-dashboard")
@require_educator_user
def admin_class_dashboard():
    class_filter = request.args.get("className", "").strip()
    school_filter = request.args.get("school", "").strip()

    all_students = _build_student_progress_rows()
    by_class = {}
    for row in all_students:
        cname = row["className"]
        bucket = by_class.setdefault(
            cname,
            {
                "className": cname,
                "studentCount": 0,
                "activeStudents": 0,
                "totalXp": 0,
                "quizAttempts": 0,
                "quizPassed": 0,
                "scoreSum": 0.0,
                "scoredStudents": 0,
                "missionsCompleted": 0,
                "challengesApproved": 0,
            },
        )
        bucket["studentCount"] += 1
        if row["isActive"]:
            bucket["activeStudents"] += 1
        bucket["totalXp"] += row["xp"]
        bucket["quizAttempts"] += row["quizAttempts"]
        bucket["quizPassed"] += row["quizPassed"]
        if row["quizAttempts"] > 0:
            bucket["scoreSum"] += row["avgScore"]
            bucket["scoredStudents"] += 1
        bucket["missionsCompleted"] += row["missionsCompleted"]
        bucket["challengesApproved"] += row["challengesApproved"]

    classes = []
    for cname in sorted(by_class):
        b = by_class[cname]
        count = b["studentCount"]
        attempts = b["quizAttempts"]
        classes.append({
            "className": cname,
            "studentCount": count,
            "activeStudents": b["activeStudents"],
            "avgXp": round(b["totalXp"] / count, 1) if count else 0.0,
            "quizAttempts": attempts,
            "quizPassRate": round((b["quizPassed"] / attempts) * 100, 1) if attempts else 0.0,
            "avgQuizScore": round(b["scoreSum"] / b["scoredStudents"], 1) if b["scoredStudents"] else 0.0,
            "missionsCompleted": b["missionsCompleted"],
            "challengesApproved": b["challengesApproved"],
        })

    filtered_students = (
        _build_student_progress_rows(class_filter=class_filter or None, school_filter=school_filter or None)
        if (class_filter or school_filter)
        else all_students
    )

    total_attempts = sum(s["quizAttempts"] for s in filtered_students)
    total_passed = sum(s["quizPassed"] for s in filtered_students)
    scored = [s["avgScore"] for s in filtered_students if s["quizAttempts"] > 0]

    return jsonify({
        "overview": {
            "totalClasses": len(classes),
            "totalStudents": len(filtered_students),
            "totalQuizAttempts": total_attempts,
            "quizPassRate": round((total_passed / total_attempts) * 100, 1) if total_attempts else 0.0,
            "overallAvgScore": round(sum(scored) / len(scored), 1) if scored else 0.0,
            "totalMissionsCompleted": sum(s["missionsCompleted"] for s in filtered_students),
            "pendingChallengeReviews": ChallengeSubmission.query.filter_by(status="pending").count(),
        },
        "classes": classes,
        "students": filtered_students,
    })


@educator_bp.patch("/admin/students/<int:user_id>/class")
@require_educator_user
def admin_update_student_class(user_id):
    student = db.session.get(User, user_id)
    if not student:
        return jsonify({"error": "Student not found"}), 404
    data = request.get_json(silent=True) or {}
    if "className" in data:
        student.class_name = str(data["className"] or "").strip()[:50] or None
    if "school" in data:
        student.school = str(data["school"] or "").strip()[:100] or None
    db.session.commit()
    return jsonify({
        "message": "Student class updated",
        "student": {
            "id": student.id,
            "name": student.name,
            "className": student.class_name or "Unassigned",
            "school": student.school or "",
        },
    })


@educator_bp.get("/admin/teacher-dashboard")
@require_educator_user
def admin_teacher_dashboard():
    students = _build_student_progress_rows()
    needs_support = [
        s for s in students if s["quizAttempts"] == 0 or s["avgScore"] < 60
    ][:10]
    top_students = sorted(students, key=lambda s: (s["xp"], s["levelsPassed"]), reverse=True)[:5]

    pending_subs = (
        ChallengeSubmission.query.options(
            joinedload(ChallengeSubmission.user),
            joinedload(ChallengeSubmission.challenge),
        )
        .filter_by(status="pending")
        .order_by(ChallengeSubmission.created_at.desc())
        .limit(10)
        .all()
    )
    missions = Mission.query.order_by(Mission.created_at.desc()).all()
    total_attempts = sum(s["quizAttempts"] for s in students)
    total_passed = sum(s["quizPassed"] for s in students)

    return jsonify({
        "overview": {
            "totalStudents": len(students),
            "totalClasses": len({s["className"] for s in students}),
            "pendingReviews": ChallengeSubmission.query.filter_by(status="pending").count(),
            "activeMissions": Mission.query.filter_by(active=True).count(),
            "customGamesCount": CustomGame.query.filter_by(active=True).count(),
            "passRate": round((total_passed / total_attempts) * 100, 1) if total_attempts else 0.0,
        },
        "needsSupport": needs_support,
        "topStudents": top_students,
        "pendingSubmissions": [
            {
                "id": sub.id,
                "challengeTitle": sub.challenge.title if sub.challenge else "",
                "userName": sub.user.name if sub.user else "",
                "userEmail": sub.user.email if sub.user else "",
                "reflection": sub.reflection,
                "evidenceName": sub.evidence_original_name or "",
                "submittedAt": sub.created_at.isoformat() if sub.created_at else None,
            }
            for sub in pending_subs
        ],
        "missions": [
            {
                **m.to_dict(),
                "className": m.class_name,
                "school": m.school or "",
                "active": bool(m.active),
            }
            for m in missions
        ],
    })


@educator_bp.post("/admin/missions")
@require_educator_user
def admin_create_mission():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()[:120]
    description = (data.get("description") or "").strip()[:1000]
    frequency = (data.get("frequency") or "daily").strip().lower()
    class_name = (data.get("className") or "All Classes").strip()[:50]
    school = (data.get("school") or "").strip()[:100] or None
    try:
        points = max(5, min(500, int(data.get("points", 25))))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid mission points"}), 400

    if not title or not description:
        return jsonify({"error": "Title and description are required"}), 400
    if frequency not in ("daily", "weekly"):
        return jsonify({"error": "Frequency must be daily or weekly"}), 400

    mission = Mission(
        title=title,
        description=description,
        frequency=frequency,
        points=points,
        class_name=class_name,
        school=school,
        created_by=g.current_user.id,
        active=True,
    )
    db.session.add(mission)
    db.session.commit()
    return jsonify({
        "mission": {**mission.to_dict(), "className": mission.class_name, "active": mission.active}
    }), 201


@educator_bp.patch("/admin/missions/<int:mission_id>")
@require_educator_user
def admin_update_mission(mission_id):
    mission = db.session.get(Mission, mission_id)
    if not mission:
        return jsonify({"error": "Mission not found"}), 404
    data = request.get_json(silent=True) or {}
    if "active" in data:
        mission.active = bool(data["active"])
    if "title" in data:
        t = str(data["title"]).strip()[:120]
        if t:
            mission.title = t
    if "description" in data:
        d = str(data["description"]).strip()[:1000]
        if d:
            mission.description = d
    if "points" in data:
        mission.points = max(5, min(500, int(data["points"])))
    db.session.commit()
    return jsonify({
        "mission": {**mission.to_dict(), "className": mission.class_name, "active": mission.active}
    })


# --- CUSTOM GAME CREATOR & PLAY ---


@educator_bp.get("/admin/custom-games")
@require_educator_user
def admin_list_custom_games():
    games = CustomGame.query.order_by(CustomGame.created_at.desc(), CustomGame.id.desc()).all()
    return jsonify({"games": [game.to_dict(include_answers=True) for game in games]})


@educator_bp.post("/admin/custom-games")
@require_educator_user
def admin_create_custom_game():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()[:140]
    game_type = (data.get("gameType") or "").strip().lower()
    category = (data.get("category") or "general").strip()[:60] or "general"
    description = (data.get("description") or "").strip()[:400]
    try:
        xp_reward = max(5, min(200, int(data.get("xpReward", 30))))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid xpReward"}), 400

    if not title:
        return jsonify({"error": "Game title is required"}), 400
    cleaned_config, err = _validate_custom_game_config(game_type, data.get("config"))
    if err:
        return jsonify({"error": err}), 400

    game = CustomGame(
        title=title,
        game_type=game_type,
        category=category,
        description=description,
        config_json=json.dumps(cleaned_config),
        xp_reward=xp_reward,
        active=bool(data.get("active", True)),
        created_by=g.current_user.id,
    )
    db.session.add(game)
    db.session.commit()
    return jsonify({"game": game.to_dict(include_answers=True)}), 201


@educator_bp.patch("/admin/custom-games/<int:game_id>")
@require_educator_user
def admin_update_custom_game(game_id):
    game = db.session.get(CustomGame, game_id)
    if not game:
        return jsonify({"error": "Custom game not found"}), 404
    data = request.get_json(silent=True) or {}
    if "title" in data:
        title = str(data["title"]).strip()[:140]
        if not title:
            return jsonify({"error": "Title cannot be empty"}), 400
        game.title = title
    if "description" in data:
        game.description = str(data["description"]).strip()[:400]
    if "category" in data:
        game.category = str(data["category"]).strip()[:60] or game.category
    if "xpReward" in data:
        game.xp_reward = max(5, min(200, int(data["xpReward"])))
    if "active" in data:
        game.active = bool(data["active"])
    if "config" in data:
        cleaned_config, err = _validate_custom_game_config(game.game_type, data["config"])
        if err:
            return jsonify({"error": err}), 400
        game.config_json = json.dumps(cleaned_config)
    db.session.commit()
    return jsonify({"game": game.to_dict(include_answers=True)})


@educator_bp.delete("/admin/custom-games/<int:game_id>")
@require_educator_user
def admin_delete_custom_game(game_id):
    game = db.session.get(CustomGame, game_id)
    if not game:
        return jsonify({"error": "Custom game not found"}), 404
    db.session.delete(game)
    db.session.commit()
    return jsonify({"message": "Custom game deleted"})


@educator_bp.get("/custom-games")
@require_authenticated_user
def list_public_custom_games():
    games = CustomGame.query.filter_by(active=True).order_by(CustomGame.created_at.desc(), CustomGame.id.desc()).all()
    return jsonify({"games": [game.to_dict(include_answers=False) for game in games]})


@educator_bp.get("/custom-games/<int:game_id>")
@require_authenticated_user
def get_public_custom_game(game_id):
    game = CustomGame.query.filter_by(id=game_id, active=True).first()
    if not game:
        return jsonify({"error": "Custom game not found"}), 404
    return jsonify({"game": game.to_dict(include_answers=False)})


@educator_bp.post("/custom-games/<int:game_id>/submit")
@require_authenticated_user
def submit_custom_game(game_id):
    game = CustomGame.query.filter_by(id=game_id, active=True).first()
    if not game:
        return jsonify({"error": "Custom game not found"}), 404

    data = request.get_json(silent=True) or {}
    answers = data.get("answers")
    if not isinstance(answers, (dict, list)):
        return jsonify({"error": "Answers must be provided"}), 400

    config = json.loads(game.config_json or "{}")
    correct = 0
    total = 0

    def _lookup(idx, key_name=None):
        if isinstance(answers, list):
            return answers[idx] if idx < len(answers) else None
        if key_name and key_name in answers:
            return answers[key_name]
        return answers.get(str(idx), answers.get(idx))

    if game.game_type == "quiz":
        questions = config.get("questions", [])
        total = len(questions)
        for idx, q in enumerate(questions):
            chosen = _lookup(idx)
            try:
                if chosen is not None and not isinstance(chosen, bool) and int(chosen) == int(q["correctIndex"]):
                    correct += 1
            except (TypeError, ValueError):
                continue
    elif game.game_type == "word_puzzle":
        words = config.get("words", [])
        total = len(words)
        for idx, w in enumerate(words):
            guess = str(_lookup(idx) or "").strip().upper()
            if guess and guess == str(w["word"]).strip().upper():
                correct += 1
    elif game.game_type == "drag_and_drop":
        items = config.get("items", [])
        total = len(items)
        for idx, item in enumerate(items):
            chosen_bin = str(_lookup(idx, key_name=item["name"]) or "").strip().lower()
            if chosen_bin and chosen_bin == str(item["bin"]).strip().lower():
                correct += 1

    score_pct = round((correct / total) * 100) if total else 0
    xp_earned = round(game.xp_reward * (correct / total)) if total and correct > 0 else 0
    coins_earned = correct * 2 if correct > 0 else 0

    award_xp_and_coins(
        g.current_user,
        xp_earned,
        coins_earned,
        source_type="custom_game",
        source_id=game.id,
        description=f"Played custom {game.game_type}: {game.title}",
    )
    db.session.flush()
    new_badges = evaluate_and_award_badges(g.current_user)
    db.session.commit()

    return jsonify({
        "correct": correct,
        "total": total,
        "scorePercentage": score_pct,
        "xpEarned": xp_earned,
        "coinsEarned": coins_earned,
        "totalXp": g.current_user.xp or 0,
        "totalEcoCoins": g.current_user.eco_coins or 0,
        "newBadges": new_badges,
    })
