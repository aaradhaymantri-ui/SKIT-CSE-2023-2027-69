# models.py
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

# 1. Initialize the database
db = SQLAlchemy()


# 2. Define the User Model
class User(db.Model):
    # Explicit table name avoids collision with PostgreSQL's reserved 'user' keyword in Supabase
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=True)
    email = db.Column(db.String(100), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    roll_number = db.Column(db.String(50))
    school = db.Column(db.String(100))
    class_name = db.Column(db.String(50))
    password_hash = db.Column(db.String(256))
    role = db.Column(db.String(20), nullable=False, default="user")
    account_type = db.Column(db.String(20), nullable=False, default="student")
    teacher_status = db.Column(db.String(20), nullable=False, default="none")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    is_super_admin = db.Column(db.Boolean, nullable=False, default=False)
    xp = db.Column(db.Integer, nullable=False, default=0)
    eco_coins = db.Column(db.Integer, nullable=False, default=0)
    recovery_question = db.Column(db.String(200), nullable=True)
    recovery_answer_hash = db.Column(db.String(256), nullable=True)
    backup_code_hash = db.Column(db.String(256), nullable=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def set_recovery_answer(self, answer):
        normalized = " ".join(answer.strip().lower().split())
        self.recovery_answer_hash = generate_password_hash(normalized)

    def check_recovery_answer(self, answer):
        if not self.recovery_answer_hash or not isinstance(answer, str):
            return False
        normalized = " ".join(answer.strip().lower().split())
        return check_password_hash(self.recovery_answer_hash, normalized)

    def set_backup_code(self, code):
        normalized = code.strip().upper()
        self.backup_code_hash = generate_password_hash(normalized)

    def check_backup_code(self, code):
        if not self.backup_code_hash or not isinstance(code, str):
            return False
        return check_password_hash(self.backup_code_hash, code.strip().upper())

    def auto_username(self):
        if self.username and self.username.strip():
            return self.username.strip()
        base = "".join(ch for ch in self.name.lower() if ch.isalnum() or ch in "-_ ")
        base = base.strip().replace(" ", "-")
        if not base:
            base = "user"
        candidate = base[:40]
        count = 2
        while db.session.query(User.id).filter(
            db.func.lower(User.username) == candidate.lower(),
            User.id != self.id,
        ).first():
            suffix = f"-{count}"
            candidate = f"{base[:40-len(suffix)]}{suffix}"
            count += 1
        self.username = candidate
        return self.username

    def to_dict(self):
        normalized_role = (
            "admin"
            if self.role == "admin"
            else ("teacher" if self.role == "teacher" else "user")
        )
        normalized_account_type = (
            "teacher"
            if self.account_type == "teacher" or normalized_role in ("teacher", "admin")
            else "student"
        )
        normalized_teacher_status = (
            "approved"
            if normalized_role in ("teacher", "admin")
            else (self.teacher_status or "none")
        )
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "role": normalized_role,
            "account_type": normalized_account_type,
            "teacher_status": normalized_teacher_status,
            "is_active": self.is_active,
            "is_super_admin": self.is_super_admin,
            "xp": self.xp or 0,
            "eco_coins": self.eco_coins or 0,
            "has_recovery": bool(self.recovery_question and self.recovery_answer_hash),
        }


class Mission(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(1000), nullable=False)
    frequency = db.Column(db.String(10), nullable=False)
    points = db.Column(db.Integer, nullable=False)
    class_name = db.Column(db.String(50), nullable=False, index=True)
    school = db.Column(db.String(100), nullable=True, index=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    active = db.Column(db.Boolean, nullable=False, default=True)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "frequency": self.frequency,
            "points": self.points,
            "createdAt": self.created_at.isoformat()
        }


class MissionCompletion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    mission_id = db.Column(db.Integer, db.ForeignKey("mission.id"), nullable=False)
    user_id = db.Column("student_id", db.Integer, db.ForeignKey("users.id"), nullable=False)
    period_key = db.Column(db.String(10), nullable=False)
    reflection = db.Column(db.String(500), nullable=False)
    points_earned = db.Column(db.Integer, nullable=False)
    completed_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    mission = db.relationship("Mission")
    user = db.relationship("User")
    __table_args__ = (
        db.UniqueConstraint("mission_id", "student_id", "period_key"),
    )


class AuthSession(db.Model):
    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    refresh_token_hash = db.Column(db.String(64), nullable=False, unique=True)
    csrf_token_hash = db.Column(db.String(64), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.now())
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    revoked_at = db.Column(db.DateTime, nullable=True)
    user = db.relationship("User")
