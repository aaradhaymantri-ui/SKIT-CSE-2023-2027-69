from models import db


class Category(db.Model):
    __tablename__ = "quiz_categories"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(60), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(300), nullable=False, default="")
    icon = db.Column(db.String(16), nullable=False, default="🌱")

    levels = db.relationship("Level", backref="category", lazy="select")

    def to_dict(self):
        return {
            "id": self.id,
            "slug": self.slug,
            "name": self.name,
            "description": self.description,
            "icon": self.icon,
        }


class Level(db.Model):
    __tablename__ = "quiz_levels"

    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey("quiz_categories.id"), nullable=False, index=True)
    level_number = db.Column(db.Integer, unique=True, nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False)
    difficulty_weight = db.Column(db.Integer, nullable=False, default=10)
    pass_percentage = db.Column(db.Integer, nullable=False, default=60)
    xp_reward = db.Column(db.Integer, nullable=False, default=50)
    coin_reward = db.Column(db.Integer, nullable=False, default=15)

    def to_dict(self):
        return {
            "id": self.id,
            "categoryId": self.category_id,
            "categorySlug": self.category.slug if self.category else None,
            "categoryName": self.category.name if self.category else None,
            "levelNumber": self.level_number,
            "title": self.title,
            "difficultyWeight": self.difficulty_weight,
            "passPercentage": self.pass_percentage,
            "xpReward": self.xp_reward,
            "coinReward": self.coin_reward,
        }


class QuizQuestion(db.Model):
    __tablename__ = "quiz_questions"

    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(60), nullable=False, default="general", index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("quiz_categories.id"), nullable=True, index=True)
    level_id = db.Column(db.Integer, db.ForeignKey("quiz_levels.id"), nullable=True, index=True)
    question = db.Column(db.String(500), nullable=False)
    option_a = db.Column(db.String(200), nullable=False)
    option_b = db.Column(db.String(200), nullable=False)
    option_c = db.Column(db.String(200), nullable=False)
    option_d = db.Column(db.String(200), nullable=False)
    correct_option = db.Column(db.String(1), nullable=False)  # 'a', 'b', 'c' or 'd'
    difficulty_weight = db.Column(db.Integer, nullable=False, default=10)
    explanation = db.Column(db.String(400), nullable=True)

    answer_options = db.relationship("AnswerOption", backref="question", lazy="select", cascade="all, delete-orphan")

    def to_dict(self):
        # The correct answer is deliberately omitted from API responses.
        if self.answer_options:
            opts = {opt.option_key: opt.option_text for opt in sorted(self.answer_options, key=lambda o: o.option_key)}
        else:
            opts = {
                "a": self.option_a,
                "b": self.option_b,
                "c": self.option_c,
                "d": self.option_d,
            }
        return {
            "id": self.id,
            "category": self.category,
            "levelId": self.level_id,
            "question": self.question,
            "difficultyWeight": self.difficulty_weight or 10,
            "options": opts,
        }


class AnswerOption(db.Model):
    __tablename__ = "quiz_answer_options"

    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey("quiz_questions.id"), nullable=False, index=True)
    option_key = db.Column(db.String(1), nullable=False)  # 'a', 'b', 'c', 'd'
    option_text = db.Column(db.String(200), nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)

    __table_args__ = (
        db.UniqueConstraint("question_id", "option_key"),
    )


class UserLevelProgress(db.Model):
    __tablename__ = "user_level_progress"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    level_id = db.Column(db.Integer, db.ForeignKey("quiz_levels.id"), nullable=False, index=True)
    unlocked = db.Column(db.Boolean, nullable=False, default=False)
    passed = db.Column(db.Boolean, nullable=False, default=False)
    best_score = db.Column(db.Integer, nullable=False, default=0)
    attempts_count = db.Column(db.Integer, nullable=False, default=0)
    unlocked_at = db.Column(db.DateTime, nullable=True)
    passed_at = db.Column(db.DateTime, nullable=True)

    level = db.relationship("Level")
    __table_args__ = (
        db.UniqueConstraint("user_id", "level_id"),
    )


class QuizSession(db.Model):
    __tablename__ = "quiz_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    level_id = db.Column(db.Integer, db.ForeignKey("quiz_levels.id"), nullable=True, index=True)
    category = db.Column(db.String(60), nullable=False, default="general")
    is_daily = db.Column(db.Boolean, nullable=False, default=False)
    daily_date = db.Column(db.String(10), nullable=True, index=True)
    question_ids_json = db.Column(db.Text, nullable=False)
    answers_json = db.Column(db.Text, nullable=False, default="{}")
    current_index = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="in_progress", index=True)
    started_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    updated_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now(), onupdate=db.func.now())

    level = db.relationship("Level")


class QuizAttempt(db.Model):
    __tablename__ = "quiz_attempts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    level_id = db.Column(db.Integer, db.ForeignKey("quiz_levels.id"), nullable=True, index=True)
    session_id = db.Column(db.Integer, db.ForeignKey("quiz_sessions.id"), nullable=True)
    category = db.Column(db.String(60), nullable=False, index=True)
    total = db.Column(db.Integer, nullable=False)
    correct = db.Column(db.Integer, nullable=False)
    score_percentage = db.Column(db.Integer, nullable=False, default=0)
    passed = db.Column(db.Boolean, nullable=False, default=False)
    is_daily = db.Column(db.Boolean, nullable=False, default=False)
    points_earned = db.Column(db.Integer, nullable=False, default=0)
    xp_earned = db.Column(db.Integer, nullable=False, default=0)
    coins_earned = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, server_default=db.func.now(), index=True)


class QuizQuestionResult(db.Model):
    __tablename__ = "quiz_question_results"

    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("quiz_attempts.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("quiz_questions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
