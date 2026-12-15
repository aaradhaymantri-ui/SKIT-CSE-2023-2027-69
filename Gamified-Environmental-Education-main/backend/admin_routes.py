import base64
import csv
from datetime import datetime, timezone
from functools import wraps
import hashlib
import hmac
import io
import json
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy import func, or_

from auth_helpers import require_authenticated_user
from gamification_models import Badge, Challenge, ChallengeSubmission, EcoFactTip, UserBadge
from gamification_service import calculate_user_streak
from models import MissionCompletion, User, db
from quiz_models import (
    AnswerOption,
    Category,
    Level,
    QuizAttempt,
    QuizQuestion,
    QuizQuestionResult,
    UserLevelProgress,
)

admin_bp = Blueprint("admin", __name__)

BACKUP_FORMAT = "ecoquest-encrypted-backup-v1"
BACKUP_ALGORITHM = "PBKDF2-HMAC-SHA256+AES-256-GCM"
BACKUP_SCHEMA_VERSION = 1
PBKDF2_ITERATIONS = 100_000


def require_admin_user(view):
    """Require an authenticated active user with the admin role."""

    @wraps(view)
    @require_authenticated_user
    def wrapped(*args, **kwargs):
        if g.current_user.role != "admin":
            return jsonify({"error": "Admin access required"}), 403
        return view(*args, **kwargs)

    return wrapped


def require_educator_user(view):
    """Require an authenticated active user with the teacher or admin role."""

    @wraps(view)
    @require_authenticated_user
    def wrapped(*args, **kwargs):
        if g.current_user.role not in ("admin", "teacher"):
            return jsonify({"error": "Teacher or admin access required"}), 403
        return view(*args, **kwargs)

    return wrapped


def _derive_backup_key(secret_text, salt):
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=PBKDF2_ITERATIONS,
    )
    return kdf.derive(secret_text.encode("utf-8"))


def _resolve_backup_secret(passphrase):
    if isinstance(passphrase, str) and passphrase.strip():
        if len(passphrase.strip()) < 8:
            raise ValueError("Passphrase must be at least 8 characters")
        return passphrase.strip()
    configured = os.environ.get("BACKUP_ENCRYPTION_KEY") or current_app.config["SECRET_KEY"]
    if isinstance(configured, bytes):
        return configured.decode("utf-8", errors="ignore")
    return str(configured)


def encrypt_backup_payload(payload, passphrase=None):
    """Encrypt a JSON-serializable backup payload using PBKDF2-HMAC-SHA256 + AES-256-GCM."""
    secret = _resolve_backup_secret(passphrase)
    salt = os.urandom(16)
    nonce = os.urandom(12)
    key = _derive_backup_key(secret, salt)
    plaintext = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    checksum = hashlib.sha256(plaintext).hexdigest()
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, BACKUP_FORMAT.encode("utf-8"))
    return {
        "format": BACKUP_FORMAT,
        "schemaVersion": BACKUP_SCHEMA_VERSION,
        "algorithm": BACKUP_ALGORITHM,
        "checksum": checksum,
        "salt": base64.urlsafe_b64encode(salt).decode("ascii"),
        "nonce": base64.urlsafe_b64encode(nonce).decode("ascii"),
        "ciphertext": base64.urlsafe_b64encode(ciphertext).decode("ascii"),
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }


def decrypt_backup_payload(envelope, passphrase=None):
    """Decrypt and authenticate an encrypted backup envelope."""
    if not isinstance(envelope, dict) or envelope.get("format") != BACKUP_FORMAT:
        raise ValueError("Unsupported backup format")
    schema_version = envelope.get("schemaVersion", 1)
    if not isinstance(schema_version, int) or isinstance(schema_version, bool) or not (1 <= schema_version <= BACKUP_SCHEMA_VERSION):
        raise ValueError("Unsupported backup schema version")
    secret = _resolve_backup_secret(passphrase)
    for field in ("salt", "nonce", "ciphertext"):
        if not isinstance(envelope.get(field), str) or not envelope.get(field):
            raise ValueError("Malformed encrypted backup payload")
    try:
        salt = base64.urlsafe_b64decode(envelope["salt"].encode("ascii"))
        nonce = base64.urlsafe_b64decode(envelope["nonce"].encode("ascii"))
        ciphertext = base64.urlsafe_b64decode(envelope["ciphertext"].encode("ascii"))
    except (KeyError, ValueError, TypeError) as exc:
        raise ValueError("Malformed encrypted backup payload") from exc

    if len(salt) != 16 or len(nonce) != 12 or not ciphertext:
        raise ValueError("Malformed encrypted backup payload")

    key = _derive_backup_key(secret, salt)
    try:
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, BACKUP_FORMAT.encode("utf-8"))
    except InvalidTag as exc:
        raise ValueError("Invalid backup passphrase or corrupted backup") from exc

    expected_checksum = envelope.get("checksum")
    if expected_checksum is not None:
        if not isinstance(expected_checksum, str):
            raise ValueError("Malformed backup checksum")
        actual_checksum = hashlib.sha256(plaintext).hexdigest()
        if not hmac.compare_digest(actual_checksum, expected_checksum):
            raise ValueError("Backup integrity checksum mismatch")

    try:
        snapshot = json.loads(plaintext.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError("Invalid backup passphrase or corrupted backup") from exc
    if not isinstance(snapshot, dict):
        raise ValueError("Corrupted backup snapshot structure")
    return snapshot


def _question_admin_dict(q):
    data = q.to_dict()
    data["correctOption"] = q.correct_option
    data["explanation"] = q.explanation or ""
    data["categoryId"] = q.category_id
    return data


def _sync_question_options(question_obj):
    existing = {opt.option_key: opt for opt in question_obj.answer_options}
    mapping = {
        "a": question_obj.option_a,
        "b": question_obj.option_b,
        "c": question_obj.option_c,
        "d": question_obj.option_d,
    }
    for key, text in mapping.items():
        if key in existing:
            existing[key].option_text = text
            existing[key].is_correct = key == question_obj.correct_option
        else:
            db.session.add(
                AnswerOption(
                    question_id=question_obj.id,
                    option_key=key,
                    option_text=text,
                    is_correct=(key == question_obj.correct_option),
                )
            )


def _non_negative_int(value, default=0):
    if isinstance(value, bool):
        raise ValueError("Boolean is not a valid integer")
    parsed = int(value if value is not None else default)
    if parsed < 0:
        raise ValueError("Value must be non-negative")
    return parsed


def _apply_progress_records(records, mode="merge"):
    if mode not in ("merge", "overwrite"):
        raise ValueError("Mode must be merge or overwrite")

    levels_by_num = {lv.level_number: lv for lv in Level.query.all()}
    badges_by_code = {b.code.upper(): b for b in Badge.query.all()}

    updated_users = 0
    levels_imported = 0
    badges_awarded = 0
    skipped = []

    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            skipped.append({"index": idx, "reason": "Record must be an object"})
            continue
        raw_email = rec.get("email")
        if not isinstance(raw_email, str) or not raw_email.strip():
            skipped.append({"index": idx, "reason": "Missing email"})
            continue
        email = raw_email.strip().lower()
        user = User.query.filter(func.lower(User.email) == email).first()
        if not user:
            skipped.append({"email": email, "reason": "User not found"})
            continue

        try:
            if "xp" in rec and rec["xp"] not in ("", None):
                xp_val = _non_negative_int(rec["xp"])
                user.xp = xp_val if mode == "overwrite" else max(user.xp or 0, xp_val)
            coins_raw = rec.get("ecoCoins", rec.get("eco_coins"))
            if coins_raw not in ("", None):
                coins_val = _non_negative_int(coins_raw)
                user.eco_coins = coins_val if mode == "overwrite" else max(user.eco_coins or 0, coins_val)
        except (TypeError, ValueError):
            skipped.append({"email": email, "reason": "Invalid XP or ecoCoins value"})
            continue

        raw_levels = rec.get("passedLevels", rec.get("passed_levels", []))
        if isinstance(raw_levels, str):
            raw_levels = [p.strip() for p in raw_levels.replace(",", ";").split(";") if p.strip()]
        if isinstance(raw_levels, list):
            for lv_item in raw_levels:
                try:
                    lv_num = int(lv_item)
                except (TypeError, ValueError):
                    continue
                lv = levels_by_num.get(lv_num)
                if not lv:
                    continue
                prog = UserLevelProgress.query.filter_by(user_id=user.id, level_id=lv.id).first()
                if not prog:
                    prog = UserLevelProgress(
                        user_id=user.id,
                        level_id=lv.id,
                        unlocked=True,
                        passed=True,
                        best_score=max(60, lv.pass_percentage),
                        attempts_count=1,
                        unlocked_at=datetime.utcnow(),
                        passed_at=datetime.utcnow(),
                    )
                    db.session.add(prog)
                    levels_imported += 1
                elif not prog.passed:
                    prog.unlocked = True
                    prog.passed = True
                    prog.best_score = max(prog.best_score or 0, lv.pass_percentage)
                    prog.unlocked_at = prog.unlocked_at or datetime.utcnow()
                    prog.passed_at = prog.passed_at or datetime.utcnow()
                    levels_imported += 1

        raw_badges = rec.get("badgeCodes", rec.get("badge_codes", []))
        if isinstance(raw_badges, str):
            raw_badges = [b.strip() for b in raw_badges.replace(",", ";").split(";") if b.strip()]
        if isinstance(raw_badges, list):
            for code in raw_badges:
                if not isinstance(code, str):
                    continue
                badge = badges_by_code.get(code.strip().upper())
                if not badge:
                    continue
                if not UserBadge.query.filter_by(user_id=user.id, badge_id=badge.id).first():
                    db.session.add(UserBadge(user_id=user.id, badge_id=badge.id))
                    badges_awarded += 1

        updated_users += 1

    db.session.commit()
    return {
        "updatedUsers": updated_users,
        "levelsImported": levels_imported,
        "badgesAwarded": badges_awarded,
        "skipped": skipped,
    }


# --- CATEGORIES ---


@admin_bp.get("/admin/categories")
@require_admin_user
def admin_list_categories():
    cats = Category.query.order_by(Category.id).all()
    level_counts = dict(
        db.session.query(Level.category_id, func.count(Level.id))
        .group_by(Level.category_id)
        .all()
    )
    q_counts = dict(
        db.session.query(QuizQuestion.category, func.count(QuizQuestion.id))
        .group_by(QuizQuestion.category)
        .all()
    )
    return jsonify({
        "categories": [
            {
                **c.to_dict(),
                "levelCount": int(level_counts.get(c.id, 0)),
                "questionCount": int(q_counts.get(c.slug, 0)),
            }
            for c in cats
        ]
    })


@admin_bp.post("/admin/categories")
@require_admin_user
def admin_create_category():
    data = request.get_json(silent=True) or {}
    slug = (data.get("slug") or "").strip().lower()
    name = (data.get("name") or "").strip()
    description = (data.get("description") or "").strip()
    icon = (data.get("icon") or "🌱").strip()[:16] or "🌱"

    if not slug or not name:
        return jsonify({"error": "Category slug and name are required"}), 400
    if Category.query.filter_by(slug=slug).first():
        return jsonify({"error": "Category slug already exists"}), 409

    cat = Category(slug=slug[:60], name=name[:100], description=description[:300], icon=icon)
    db.session.add(cat)
    db.session.commit()
    return jsonify({"category": cat.to_dict()}), 201


@admin_bp.patch("/admin/categories/<int:cat_id>")
@require_admin_user
def admin_update_category(cat_id):
    cat = db.session.get(Category, cat_id)
    if not cat:
        return jsonify({"error": "Category not found"}), 404
    data = request.get_json(silent=True) or {}
    if "slug" in data:
        new_slug = str(data["slug"]).strip().lower()[:60]
        if not new_slug:
            return jsonify({"error": "Slug cannot be empty"}), 400
        conflict = Category.query.filter(Category.slug == new_slug, Category.id != cat.id).first()
        if conflict:
            return jsonify({"error": "Category slug already exists"}), 409
        old_slug = cat.slug
        cat.slug = new_slug
        QuizQuestion.query.filter_by(category=old_slug).update({"category": new_slug})
    if "name" in data:
        name = str(data["name"]).strip()[:100]
        if not name:
            return jsonify({"error": "Name cannot be empty"}), 400
        cat.name = name
    if "description" in data:
        cat.description = str(data["description"]).strip()[:300]
    if "icon" in data:
        cat.icon = str(data["icon"]).strip()[:16] or "🌱"
    db.session.commit()
    return jsonify({"category": cat.to_dict()})


@admin_bp.delete("/admin/categories/<int:cat_id>")
@require_admin_user
def admin_delete_category(cat_id):
    cat = db.session.get(Category, cat_id)
    if not cat:
        return jsonify({"error": "Category not found"}), 404
    if Level.query.filter_by(category_id=cat.id).first() or QuizQuestion.query.filter_by(category=cat.slug).first():
        return jsonify({"error": "Cannot delete category while levels or questions still reference it"}), 409
    db.session.delete(cat)
    db.session.commit()
    return jsonify({"message": "Category deleted"})


# --- LEVELS ---


@admin_bp.get("/admin/levels")
@require_admin_user
def admin_list_levels():
    category_slug = request.args.get("category", "").strip()
    query = Level.query.order_by(Level.level_number)
    if category_slug:
        cat = Category.query.filter_by(slug=category_slug).first()
        if not cat:
            return jsonify({"error": "Category not found"}), 404
        query = query.filter(Level.category_id == cat.id)
    levels = query.all()
    q_counts = dict(
        db.session.query(QuizQuestion.level_id, func.count(QuizQuestion.id))
        .group_by(QuizQuestion.level_id)
        .all()
    )
    return jsonify({
        "levels": [
            {**lv.to_dict(), "questionCount": int(q_counts.get(lv.id, 0))}
            for lv in levels
        ]
    })


@admin_bp.post("/admin/levels")
@require_admin_user
def admin_create_level():
    data = request.get_json(silent=True) or {}
    category_id = data.get("categoryId")
    level_number = data.get("levelNumber")
    title = (data.get("title") or "").strip()
    if not category_id or level_number is None or not title:
        return jsonify({"error": "categoryId, levelNumber, and title are required"}), 400
    cat = db.session.get(Category, int(category_id))
    if not cat:
        return jsonify({"error": "Category not found"}), 404
    if Level.query.filter_by(level_number=int(level_number)).first():
        return jsonify({"error": "Level number already exists"}), 409

    lv = Level(
        category_id=cat.id,
        level_number=int(level_number),
        title=title[:120],
        difficulty_weight=max(1, int(data.get("difficultyWeight", 10))),
        pass_percentage=max(1, min(100, int(data.get("passPercentage", 60)))),
        xp_reward=max(0, int(data.get("xpReward", 50))),
        coin_reward=max(0, int(data.get("coinReward", 15))),
    )
    db.session.add(lv)
    db.session.commit()
    return jsonify({"level": lv.to_dict()}), 201


@admin_bp.patch("/admin/levels/<int:level_id>")
@require_admin_user
def admin_update_level(level_id):
    lv = db.session.get(Level, level_id)
    if not lv:
        return jsonify({"error": "Level not found"}), 404
    data = request.get_json(silent=True) or {}
    if "categoryId" in data:
        cat = db.session.get(Category, int(data["categoryId"]))
        if not cat:
            return jsonify({"error": "Category not found"}), 404
        lv.category_id = cat.id
    if "levelNumber" in data:
        num = int(data["levelNumber"])
        conflict = Level.query.filter(Level.level_number == num, Level.id != lv.id).first()
        if conflict:
            return jsonify({"error": "Level number already exists"}), 409
        lv.level_number = num
    if "title" in data:
        title = str(data["title"]).strip()[:120]
        if not title:
            return jsonify({"error": "Title cannot be empty"}), 400
        lv.title = title
    if "difficultyWeight" in data:
        lv.difficulty_weight = max(1, int(data["difficultyWeight"]))
    if "passPercentage" in data:
        lv.pass_percentage = max(1, min(100, int(data["passPercentage"])))
    if "xpReward" in data:
        lv.xp_reward = max(0, int(data["xpReward"]))
    if "coinReward" in data:
        lv.coin_reward = max(0, int(data["coinReward"]))
    db.session.commit()
    return jsonify({"level": lv.to_dict()})


@admin_bp.delete("/admin/levels/<int:level_id>")
@require_admin_user
def admin_delete_level(level_id):
    lv = db.session.get(Level, level_id)
    if not lv:
        return jsonify({"error": "Level not found"}), 404
    if QuizQuestion.query.filter_by(level_id=lv.id).first() or UserLevelProgress.query.filter_by(level_id=lv.id).first():
        return jsonify({"error": "Cannot delete level while questions or user progress reference it"}), 409
    db.session.delete(lv)
    db.session.commit()
    return jsonify({"message": "Level deleted"})


# --- QUESTIONS ---


@admin_bp.get("/admin/questions")
@require_admin_user
def admin_list_questions():
    category = request.args.get("category", "").strip()
    level_id = request.args.get("levelId", "").strip()
    search = request.args.get("search", "").strip()
    try:
        limit = max(1, min(int(request.args.get("limit", 50)), 200))
    except ValueError:
        limit = 50
    try:
        offset = max(0, int(request.args.get("offset", 0)))
    except ValueError:
        offset = 0

    query = QuizQuestion.query
    if category:
        query = query.filter(QuizQuestion.category == category)
    if level_id:
        try:
            query = query.filter(QuizQuestion.level_id == int(level_id))
        except ValueError:
            return jsonify({"error": "Invalid levelId"}), 400
    if search:
        query = query.filter(QuizQuestion.question.ilike(f"%{search}%"))

    total = query.count()
    rows = query.order_by(QuizQuestion.id.desc()).offset(offset).limit(limit).all()
    return jsonify({
        "total": total,
        "questions": [_question_admin_dict(q) for q in rows],
    })


@admin_bp.post("/admin/questions")
@require_admin_user
def admin_create_question():
    data = request.get_json(silent=True) or {}
    category = (data.get("category") or "general").strip()[:60]
    question_text = (data.get("question") or "").strip()
    opt_a = (data.get("optionA") or "").strip()
    opt_b = (data.get("optionB") or "").strip()
    opt_c = (data.get("optionC") or "").strip()
    opt_d = (data.get("optionD") or "").strip()
    correct = (data.get("correctOption") or "").strip().lower()

    if not question_text or not all([opt_a, opt_b, opt_c, opt_d]):
        return jsonify({"error": "Question text and all four options are required"}), 400
    if correct not in ("a", "b", "c", "d"):
        return jsonify({"error": "correctOption must be a, b, c, or d"}), 400

    level_id = data.get("levelId")
    cat_obj = Category.query.filter_by(slug=category).first()
    if level_id:
        lv = db.session.get(Level, int(level_id))
        if not lv:
            return jsonify({"error": "Level not found"}), 404
        level_id = lv.id
        if not cat_obj and lv.category:
            cat_obj = lv.category
            category = lv.category.slug
    else:
        level_id = None

    q = QuizQuestion(
        category=category,
        category_id=cat_obj.id if cat_obj else None,
        level_id=level_id,
        question=question_text[:500],
        option_a=opt_a[:200],
        option_b=opt_b[:200],
        option_c=opt_c[:200],
        option_d=opt_d[:200],
        correct_option=correct,
        difficulty_weight=max(1, int(data.get("difficultyWeight", 10))),
        explanation=(data.get("explanation") or "").strip()[:400] or None,
    )
    db.session.add(q)
    db.session.flush()
    _sync_question_options(q)
    db.session.commit()
    return jsonify({"question": _question_admin_dict(q)}), 201


@admin_bp.patch("/admin/questions/<int:question_id>")
@require_admin_user
def admin_update_question(question_id):
    q = db.session.get(QuizQuestion, question_id)
    if not q:
        return jsonify({"error": "Question not found"}), 404
    data = request.get_json(silent=True) or {}

    if "category" in data:
        cat_slug = str(data["category"]).strip()[:60]
        if cat_slug:
            q.category = cat_slug
            cat_obj = Category.query.filter_by(slug=cat_slug).first()
            q.category_id = cat_obj.id if cat_obj else None
    if "levelId" in data:
        if data["levelId"] in (None, ""):
            q.level_id = None
        else:
            lv = db.session.get(Level, int(data["levelId"]))
            if not lv:
                return jsonify({"error": "Level not found"}), 404
            q.level_id = lv.id
    if "question" in data:
        txt = str(data["question"]).strip()[:500]
        if not txt:
            return jsonify({"error": "Question cannot be empty"}), 400
        q.question = txt
    for field, attr in (("optionA", "option_a"), ("optionB", "option_b"), ("optionC", "option_c"), ("optionD", "option_d")):
        if field in data:
            val = str(data[field]).strip()[:200]
            if not val:
                return jsonify({"error": f"{field} cannot be empty"}), 400
            setattr(q, attr, val)
    if "correctOption" in data:
        corr = str(data["correctOption"]).strip().lower()
        if corr not in ("a", "b", "c", "d"):
            return jsonify({"error": "correctOption must be a, b, c, or d"}), 400
        q.correct_option = corr
    if "difficultyWeight" in data:
        q.difficulty_weight = max(1, int(data["difficultyWeight"]))
    if "explanation" in data:
        q.explanation = str(data["explanation"]).strip()[:400] or None

    _sync_question_options(q)
    db.session.commit()
    return jsonify({"question": _question_admin_dict(q)})


@admin_bp.delete("/admin/questions/<int:question_id>")
@require_admin_user
def admin_delete_question(question_id):
    q = db.session.get(QuizQuestion, question_id)
    if not q:
        return jsonify({"error": "Question not found"}), 404
    QuizQuestionResult.query.filter_by(question_id=q.id).delete(synchronize_session=False)
    db.session.delete(q)
    db.session.commit()
    return jsonify({"message": "Question deleted"})


# --- BADGES ---


@admin_bp.get("/admin/badges")
@require_admin_user
def admin_list_badges():
    badges = Badge.query.order_by(Badge.id).all()
    return jsonify({"badges": [b.to_dict() for b in badges]})


@admin_bp.post("/admin/badges")
@require_admin_user
def admin_create_badge():
    data = request.get_json(silent=True) or {}
    code = (data.get("code") or "").strip().upper()[:16]
    name = (data.get("name") or "").strip()[:100]
    description = (data.get("description") or "").strip()[:300]
    icon = (data.get("icon") or "🏅").strip()[:16] or "🏅"
    criteria_type = (data.get("criteriaType") or "xp_total").strip()[:50]
    threshold = max(1, int(data.get("threshold", 1)))

    if not code or not name or not description:
        return jsonify({"error": "code, name, and description are required"}), 400
    if Badge.query.filter_by(code=code).first():
        return jsonify({"error": "Badge code already exists"}), 409

    badge = Badge(
        code=code,
        name=name,
        description=description,
        icon=icon,
        criteria_type=criteria_type,
        threshold=threshold,
    )
    db.session.add(badge)
    db.session.commit()
    return jsonify({"badge": badge.to_dict()}), 201


@admin_bp.patch("/admin/badges/<int:badge_id>")
@require_admin_user
def admin_update_badge(badge_id):
    badge = db.session.get(Badge, badge_id)
    if not badge:
        return jsonify({"error": "Badge not found"}), 404
    data = request.get_json(silent=True) or {}
    if "code" in data:
        code = str(data["code"]).strip().upper()[:16]
        if not code:
            return jsonify({"error": "Code cannot be empty"}), 400
        conflict = Badge.query.filter(Badge.code == code, Badge.id != badge.id).first()
        if conflict:
            return jsonify({"error": "Badge code already exists"}), 409
        badge.code = code
    if "name" in data:
        badge.name = str(data["name"]).strip()[:100] or badge.name
    if "description" in data:
        badge.description = str(data["description"]).strip()[:300] or badge.description
    if "icon" in data:
        badge.icon = str(data["icon"]).strip()[:16] or "🏅"
    if "criteriaType" in data:
        badge.criteria_type = str(data["criteriaType"]).strip()[:50] or badge.criteria_type
    if "threshold" in data:
        badge.threshold = max(1, int(data["threshold"]))
    db.session.commit()
    return jsonify({"badge": badge.to_dict()})


@admin_bp.delete("/admin/badges/<int:badge_id>")
@require_admin_user
def admin_delete_badge(badge_id):
    badge = db.session.get(Badge, badge_id)
    if not badge:
        return jsonify({"error": "Badge not found"}), 404
    if UserBadge.query.filter_by(badge_id=badge.id).first():
        return jsonify({"error": "Cannot delete badge that has already been awarded"}), 409
    db.session.delete(badge)
    db.session.commit()
    return jsonify({"message": "Badge deleted"})


# --- CHALLENGE DEFINITIONS ---


@admin_bp.get("/admin/challenge-definitions")
@require_admin_user
def admin_list_challenge_definitions():
    rows = Challenge.query.order_by(Challenge.code).all()
    return jsonify({"challenges": [c.to_dict() for c in rows]})


@admin_bp.post("/admin/challenge-definitions")
@require_admin_user
def admin_create_challenge_definition():
    data = request.get_json(silent=True) or {}
    code = (data.get("code") or "").strip().upper()[:16]
    title = (data.get("title") or "").strip()[:160]
    description = (data.get("description") or "").strip()[:600]
    category_slug = (data.get("categorySlug") or "sustainable-lifestyle").strip()[:60]
    xp_reward = max(0, int(data.get("xpReward", 50)))
    coin_reward = max(0, int(data.get("coinReward", 20)))
    active = bool(data.get("active", True))

    if not code or not title or not description:
        return jsonify({"error": "code, title, and description are required"}), 400
    if Challenge.query.filter_by(code=code).first():
        return jsonify({"error": "Challenge code already exists"}), 409

    ch = Challenge(
        code=code,
        title=title,
        description=description,
        category_slug=category_slug,
        xp_reward=xp_reward,
        coin_reward=coin_reward,
        active=active,
    )
    db.session.add(ch)
    db.session.commit()
    return jsonify({"challenge": ch.to_dict()}), 201


@admin_bp.patch("/admin/challenge-definitions/<int:challenge_id>")
@require_admin_user
def admin_update_challenge_definition(challenge_id):
    ch = db.session.get(Challenge, challenge_id)
    if not ch:
        return jsonify({"error": "Challenge not found"}), 404
    data = request.get_json(silent=True) or {}
    if "code" in data:
        code = str(data["code"]).strip().upper()[:16]
        conflict = Challenge.query.filter(Challenge.code == code, Challenge.id != ch.id).first()
        if conflict:
            return jsonify({"error": "Challenge code already exists"}), 409
        ch.code = code
    if "title" in data:
        ch.title = str(data["title"]).strip()[:160] or ch.title
    if "description" in data:
        ch.description = str(data["description"]).strip()[:600] or ch.description
    if "categorySlug" in data:
        ch.category_slug = str(data["categorySlug"]).strip()[:60] or ch.category_slug
    if "xpReward" in data:
        ch.xp_reward = max(0, int(data["xpReward"]))
    if "coinReward" in data:
        ch.coin_reward = max(0, int(data["coinReward"]))
    if "active" in data:
        ch.active = bool(data["active"])
    db.session.commit()
    return jsonify({"challenge": ch.to_dict()})


@admin_bp.delete("/admin/challenge-definitions/<int:challenge_id>")
@require_admin_user
def admin_delete_challenge_definition(challenge_id):
    ch = db.session.get(Challenge, challenge_id)
    if not ch:
        return jsonify({"error": "Challenge not found"}), 404
    if ChallengeSubmission.query.filter_by(challenge_id=ch.id).first():
        return jsonify({"error": "Cannot delete challenge with existing submissions; deactivate it instead"}), 409
    db.session.delete(ch)
    db.session.commit()
    return jsonify({"message": "Challenge deleted"})


# --- FACTS & TIPS ---


@admin_bp.get("/facts-tips")
def list_public_facts_tips():
    kind = request.args.get("kind", "").strip().lower()
    category = request.args.get("category", "").strip().lower()
    query = EcoFactTip.query.filter_by(active=True)
    if kind in ("fact", "tip"):
        query = query.filter_by(kind=kind)
    if category:
        query = query.filter_by(category=category)
    rows = query.order_by(EcoFactTip.id.desc()).all()
    return jsonify({"items": [item.to_dict() for item in rows]})


@admin_bp.get("/admin/facts-tips")
@require_admin_user
def admin_list_facts_tips():
    kind = request.args.get("kind", "").strip().lower()
    search = request.args.get("search", "").strip()
    query = EcoFactTip.query
    if kind in ("fact", "tip"):
        query = query.filter_by(kind=kind)
    if search:
        query = query.filter(
            or_(
                EcoFactTip.title.ilike(f"%{search}%"),
                EcoFactTip.content.ilike(f"%{search}%"),
            )
        )
    rows = query.order_by(EcoFactTip.id.desc()).all()
    return jsonify({"items": [item.to_dict() for item in rows]})


@admin_bp.post("/admin/facts-tips")
@require_admin_user
def admin_create_fact_tip():
    data = request.get_json(silent=True) or {}
    kind = (data.get("kind") or "fact").strip().lower()
    category = (data.get("category") or "general").strip()[:60]
    title = (data.get("title") or "").strip()[:140]
    content = (data.get("content") or "").strip()[:500]
    active = bool(data.get("active", True))

    if kind not in ("fact", "tip"):
        return jsonify({"error": "kind must be fact or tip"}), 400
    if not title or not content:
        return jsonify({"error": "title and content are required"}), 400

    item = EcoFactTip(kind=kind, category=category, title=title, content=content, active=active)
    db.session.add(item)
    db.session.commit()
    return jsonify({"item": item.to_dict()}), 201


@admin_bp.patch("/admin/facts-tips/<int:item_id>")
@require_admin_user
def admin_update_fact_tip(item_id):
    item = db.session.get(EcoFactTip, item_id)
    if not item:
        return jsonify({"error": "Fact or tip not found"}), 404
    data = request.get_json(silent=True) or {}
    if "kind" in data:
        kind = str(data["kind"]).strip().lower()
        if kind not in ("fact", "tip"):
            return jsonify({"error": "kind must be fact or tip"}), 400
        item.kind = kind
    if "category" in data:
        item.category = str(data["category"]).strip()[:60] or item.category
    if "title" in data:
        title = str(data["title"]).strip()[:140]
        if not title:
            return jsonify({"error": "title cannot be empty"}), 400
        item.title = title
    if "content" in data:
        content = str(data["content"]).strip()[:500]
        if not content:
            return jsonify({"error": "content cannot be empty"}), 400
        item.content = content
    if "active" in data:
        item.active = bool(data["active"])
    db.session.commit()
    return jsonify({"item": item.to_dict()})


@admin_bp.delete("/admin/facts-tips/<int:item_id>")
@require_admin_user
def admin_delete_fact_tip(item_id):
    item = db.session.get(EcoFactTip, item_id)
    if not item:
        return jsonify({"error": "Fact or tip not found"}), 404
    db.session.delete(item)
    db.session.commit()
    return jsonify({"message": "Item deleted"})


# --- PROGRESS IMPORT & ENCRYPTED BACKUP ---


def _build_backup_snapshot():
    users = User.query.order_by(User.id).all()
    prog_by_user = {}
    for prog in UserLevelProgress.query.filter_by(passed=True).all():
        if prog.level:
            prog_by_user.setdefault(prog.user_id, []).append(prog.level.level_number)

    badges_by_user = {}
    earned_badges_by_user = {}
    for ub in UserBadge.query.order_by(UserBadge.badge_id).all():
        if ub.badge:
            badges_by_user.setdefault(ub.user_id, []).append(ub.badge.code)
            earned_badges_by_user.setdefault(ub.user_id, []).append({
                "code": ub.badge.code,
                "awardedAt": ub.awarded_at.isoformat() if ub.awarded_at else None,
            })

    streak_dates_by_user = {}
    for user_id, completed_at in db.session.query(MissionCompletion.user_id, MissionCompletion.completed_at).all():
        if completed_at is not None:
            streak_dates_by_user.setdefault(user_id, set()).add(completed_at.date().isoformat())
    for user_id, created_at in db.session.query(QuizAttempt.user_id, QuizAttempt.created_at).filter_by(is_daily=True).all():
        if created_at is not None:
            streak_dates_by_user.setdefault(user_id, set()).add(created_at.date().isoformat())

    user_records = []
    active_streaks_count = 0
    for u in users:
        streak = calculate_user_streak(u.id)
        if streak > 0:
            active_streaks_count += 1
        user_records.append({
            "email": u.email,
            "name": u.name,
            "xp": u.xp or 0,
            "ecoCoins": u.eco_coins or 0,
            "streak": streak,
            "streakActivityDates": sorted(streak_dates_by_user.get(u.id, set())),
            "passedLevels": sorted(prog_by_user.get(u.id, [])),
            "badgeCodes": sorted(badges_by_user.get(u.id, [])),
            "earnedBadges": sorted(earned_badges_by_user.get(u.id, []), key=lambda b: b["code"]),
        })

    return {
        "schemaVersion": BACKUP_SCHEMA_VERSION,
        "exportedAt": datetime.now(timezone.utc).isoformat(),
        "gamificationSummary": {
            "includedFields": ["xp", "ecoCoins", "badges", "streaks", "passedLevels", "challenges", "factsTips"],
            "totalUsers": len(user_records),
            "totalXp": sum(r["xp"] for r in user_records),
            "totalEcoCoins": sum(r["ecoCoins"] for r in user_records),
            "totalBadgesAwarded": sum(len(r["badgeCodes"]) for r in user_records),
            "activeStreaksCount": active_streaks_count,
        },
        "users": user_records,
        "categories": [c.to_dict() for c in Category.query.order_by(Category.id).all()],
        "badges": [b.to_dict() for b in Badge.query.order_by(Badge.id).all()],
        "challenges": [c.to_dict() for c in Challenge.query.order_by(Challenge.id).all()],
        "factsTips": [f.to_dict() for f in EcoFactTip.query.order_by(EcoFactTip.id).all()],
    }


@admin_bp.route("/admin/backup/export", methods=["GET", "POST"])
@require_admin_user
def admin_export_encrypted_backup():
    passphrase = None
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        passphrase = data.get("passphrase")
    snapshot = _build_backup_snapshot()
    try:
        envelope = encrypt_backup_payload(snapshot, passphrase=passphrase)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(envelope)


def _inspect_backup_restore(snapshot, mode="merge"):
    if mode not in ("merge", "overwrite"):
        raise ValueError("Mode must be merge or overwrite")
    raw_users = snapshot.get("users")
    if raw_users is None:
        raw_users = []
    if not isinstance(raw_users, list):
        raise ValueError("Backup snapshot users field must be a list")

    matched_users = 0
    unmatched_emails = []
    xp_changes = 0
    invalid_records = 0

    for rec in raw_users:
        if not isinstance(rec, dict) or not isinstance(rec.get("email"), str) or not rec["email"].strip():
            invalid_records += 1
            continue
        email = rec["email"].strip().lower()
        user = User.query.filter(func.lower(User.email) == email).first()
        if not user:
            unmatched_emails.append(email)
            continue
        matched_users += 1
        rec_xp = _non_negative_int(rec.get("xp"), user.xp or 0)
        target_xp = rec_xp if mode == "overwrite" else max(user.xp or 0, rec_xp)
        if target_xp != (user.xp or 0):
            xp_changes += 1

    return {
        "schemaVersion": snapshot.get("schemaVersion", 1),
        "exportedAt": snapshot.get("exportedAt"),
        "mode": mode,
        "preview": {
            "totalRecords": len(raw_users),
            "matchedUsers": matched_users,
            "unmatchedUsers": len(unmatched_emails),
            "unmatchedSample": unmatched_emails[:10],
            "invalidRecords": invalid_records,
            "xpChanges": xp_changes,
            "catalogCounts": {
                "categories": len(snapshot.get("categories") or []),
                "badges": len(snapshot.get("badges") or []),
                "challenges": len(snapshot.get("challenges") or []),
                "factsTips": len(snapshot.get("factsTips") or []),
            },
        },
    }


@admin_bp.post("/admin/backup/verify")
@require_admin_user
def admin_verify_encrypted_backup():
    data = request.get_json(silent=True) or {}
    envelope = data.get("backup", data)
    passphrase = data.get("passphrase")
    mode = (data.get("mode") or "merge").strip().lower()
    try:
        snapshot = decrypt_backup_payload(envelope, passphrase=passphrase)
        inspection = _inspect_backup_restore(snapshot, mode=mode)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({
        "verified": True,
        "message": "Encrypted backup verified (AES-256-GCM tag and SHA-256 checksum valid; no changes applied).",
        **inspection,
    })


@admin_bp.post("/admin/backup/restore")
@require_admin_user
def admin_restore_encrypted_backup():
    data = request.get_json(silent=True) or {}
    envelope = data.get("backup", data)
    passphrase = data.get("passphrase")
    mode = (data.get("mode") or "merge").strip().lower()
    try:
        snapshot = decrypt_backup_payload(envelope, passphrase=passphrase)
        summary = _apply_progress_records(snapshot.get("users") or [], mode=mode)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"message": "Encrypted backup restored", **summary})


@admin_bp.post("/admin/progress/import")
@require_admin_user
def admin_import_progress():
    mode = "merge"
    records = None

    if request.content_type and "multipart/form-data" in request.content_type:
        mode = (request.form.get("mode") or "merge").strip().lower()
        passphrase = request.form.get("passphrase")
        uploaded = request.files.get("file")
        if not uploaded or not uploaded.filename:
            return jsonify({"error": "Upload a CSV, JSON, or encrypted backup file"}), 400
        raw_text = uploaded.read(2 * 1024 * 1024).decode("utf-8", errors="replace")
        ext = os.path.splitext(uploaded.filename)[1].lower()
        if ext == ".csv":
            reader = csv.DictReader(io.StringIO(raw_text))
            records = list(reader)
        else:
            try:
                parsed = json.loads(raw_text)
            except ValueError:
                return jsonify({"error": "Invalid JSON backup file"}), 400
            if isinstance(parsed, dict) and parsed.get("format") == BACKUP_FORMAT:
                try:
                    parsed = decrypt_backup_payload(parsed, passphrase=passphrase)
                except ValueError as exc:
                    return jsonify({"error": str(exc)}), 400
            records = parsed.get("records") if isinstance(parsed, dict) else parsed
            if records is None and isinstance(parsed, dict):
                records = parsed.get("users")
    else:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "Provide JSON payload with records or csv"}), 400
        mode = (data.get("mode") or "merge").strip().lower()
        if data.get("format") == BACKUP_FORMAT or isinstance(data.get("backup"), dict):
            envelope = data.get("backup", data)
            try:
                snapshot = decrypt_backup_payload(envelope, passphrase=data.get("passphrase"))
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 400
            records = snapshot.get("users") or []
        elif isinstance(data.get("csv"), str):
            reader = csv.DictReader(io.StringIO(data["csv"]))
            records = list(reader)
        else:
            records = data.get("records") if data.get("records") is not None else data.get("users")

    if not isinstance(records, list):
        return jsonify({"error": "Progress import requires a list of user records or CSV rows"}), 400

    try:
        summary = _apply_progress_records(records, mode=mode)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"message": "Progress import completed", **summary})


BACKUP_MODEL_MATRIX = [
    ("User", "users", "models", "partial", "Exports email, name, xp, ecoCoins; non-secret profile fields planned; secret hashes excluded"),
    ("Mission", "mission", "models", "planned", "Educator/admin mission definitions queued for full backup integration"),
    ("MissionCompletion", "mission_completion", "models", "planned", "Student mission completion history queued for full backup integration"),
    ("AuthSession", "auth_session", "models", "excluded_security", "Ephemeral auth tokens excluded by security policy"),
    ("Category", "quiz_categories", "quiz_models", "covered", "Full category catalog exported via to_dict()"),
    ("Level", "quiz_levels", "quiz_models", "planned", "Level definitions queued for full backup integration"),
    ("QuizQuestion", "quiz_questions", "quiz_models", "planned", "Question bank queued for full backup integration"),
    ("AnswerOption", "quiz_answer_options", "quiz_models", "planned", "Question answer options queued for full backup integration"),
    ("UserLevelProgress", "user_level_progress", "quiz_models", "partial", "Exports passed level numbers; best_score, attempts_count, passed_at planned"),
    ("QuizSession", "quiz_sessions", "quiz_models", "excluded_ephemeral", "In-flight quiz session state excluded"),
    ("QuizAttempt", "quiz_attempts", "quiz_models", "planned", "Historical quiz attempts queued for full backup integration"),
    ("QuizQuestionResult", "quiz_question_results", "quiz_models", "planned", "Per-question attempt analytics queued for full backup integration"),
    ("Badge", "badges", "gamification_models", "covered", "Full badge catalog exported via to_dict()"),
    ("UserBadge", "user_badges", "gamification_models", "covered", "Exports earned badge codes per user"),
    ("Challenge", "challenges", "gamification_models", "covered", "Full challenge catalog exported via to_dict()"),
    ("ChallengeSubmission", "challenge_submissions", "gamification_models", "planned", "Challenge submissions queued for full backup integration"),
    ("EcoFactTip", "eco_facts_tips", "gamification_models", "covered", "Full facts/tips catalog exported via to_dict()"),
    ("RewardTransaction", "reward_transactions", "gamification_models", "planned", "XP/Eco Coin ledger and restore audit entries queued for S5 completion"),
    ("CustomGame", "custom_games", "gamification_models", "planned", "Educator custom game definitions queued for full backup integration"),
]


GAMIFICATION_BACKUP_FIELDS = [
    {
        "key": "xp",
        "label": "Experience Points (XP)",
        "sources": ["users.xp", "reward_transactions.xp_delta"],
        "snapshotField": "users[].xp",
        "restorePolicy": "merge keeps max(current, backup); overwrite replaces balance",
    },
    {
        "key": "ecoCoins",
        "label": "Eco Coins",
        "sources": ["users.eco_coins", "reward_transactions.coin_delta"],
        "snapshotField": "users[].ecoCoins",
        "restorePolicy": "merge keeps max(current, backup); overwrite replaces balance",
    },
    {
        "key": "badges",
        "label": "Achievement Badges",
        "sources": ["badges", "user_badges.badge_id", "user_badges.awarded_at"],
        "snapshotField": "users[].badgeCodes + users[].earnedBadges + badges[]",
        "restorePolicy": "idempotent award by badge code without duplicates",
    },
    {
        "key": "streaks",
        "label": "Daily Eco Streaks",
        "sources": ["mission_completion.completed_at", "quiz_attempts.created_at (is_daily=True)"],
        "snapshotField": "users[].streak + users[].streakActivityDates",
        "restorePolicy": "derived from persisted mission and daily-quiz activity dates",
    },
]


@admin_bp.get("/admin/backup/schema")
@require_admin_user
def admin_backup_schema_review():
    """Return the reviewed backup envelope spec and database model coverage inventory."""
    models = [
        {
            "model": model,
            "table": table,
            "module": module,
            "status": status,
            "notes": notes,
        }
        for model, table, module, status, notes in BACKUP_MODEL_MATRIX
    ]
    return jsonify(
        {
            "format": BACKUP_FORMAT,
            "algorithm": BACKUP_ALGORITHM,
            "schemaVersion": BACKUP_SCHEMA_VERSION,
            "sensitiveFieldsExcluded": [
                "password_hash",
                "recovery_answer_hash",
                "backup_code_hash",
                "auth_session.*",
            ],
            "gamificationBackupFields": GAMIFICATION_BACKUP_FIELDS,
            "models": models,
        }
    )
