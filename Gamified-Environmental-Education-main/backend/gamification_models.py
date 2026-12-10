import json

from models import db


class Badge(db.Model):
    __tablename__ = "badges"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(16), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(300), nullable=False)
    icon = db.Column(db.String(16), nullable=False, default="🏅")
    criteria_type = db.Column(db.String(50), nullable=False)
    threshold = db.Column(db.Integer, nullable=False, default=1)

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "icon": self.icon,
            "criteriaType": self.criteria_type,
            "threshold": self.threshold,
        }


class UserBadge(db.Model):
    __tablename__ = "user_badges"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    badge_id = db.Column(db.Integer, db.ForeignKey("badges.id"), nullable=False, index=True)
    awarded_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())

    badge = db.relationship("Badge")
    __table_args__ = (
        db.UniqueConstraint("user_id", "badge_id"),
    )


class Challenge(db.Model):
    __tablename__ = "challenges"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(16), unique=True, nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.String(600), nullable=False)
    category_slug = db.Column(db.String(60), nullable=False, index=True)
    xp_reward = db.Column(db.Integer, nullable=False, default=50)
    coin_reward = db.Column(db.Integer, nullable=False, default=20)
    active = db.Column(db.Boolean, nullable=False, default=True)

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "title": self.title,
            "description": self.description,
            "categorySlug": self.category_slug,
            "xpReward": self.xp_reward,
            "coinReward": self.coin_reward,
            "active": self.active,
        }


class ChallengeSubmission(db.Model):
    __tablename__ = "challenge_submissions"

    id = db.Column(db.Integer, primary_key=True)
    challenge_id = db.Column(db.Integer, db.ForeignKey("challenges.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    reflection = db.Column(db.String(500), nullable=False)
    evidence_filename = db.Column(db.String(200), nullable=True)
    evidence_original_name = db.Column(db.String(200), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    feedback = db.Column(db.String(500), nullable=True)
    reviewed_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    xp_awarded = db.Column(db.Integer, nullable=False, default=0)
    coins_awarded = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    reviewed_at = db.Column(db.DateTime, nullable=True)

    challenge = db.relationship("Challenge")
    user = db.relationship("User", foreign_keys=[user_id])
    reviewer = db.relationship("User", foreign_keys=[reviewed_by])


class EcoFactTip(db.Model):
    __tablename__ = "eco_facts_tips"

    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(10), nullable=False, default="fact", index=True)  # 'fact' | 'tip'
    category = db.Column(db.String(60), nullable=False, default="general", index=True)
    title = db.Column(db.String(140), nullable=False)
    content = db.Column(db.String(500), nullable=False)
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())

    def to_dict(self):
        return {
            "id": self.id,
            "kind": self.kind,
            "category": self.category,
            "title": self.title,
            "content": self.content,
            "active": self.active,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }


class RewardTransaction(db.Model):
    __tablename__ = "reward_transactions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    xp_delta = db.Column(db.Integer, nullable=False, default=0)
    coin_delta = db.Column(db.Integer, nullable=False, default=0)
    balance_xp = db.Column(db.Integer, nullable=False, default=0)
    balance_coins = db.Column(db.Integer, nullable=False, default=0)
    source_type = db.Column(db.String(40), nullable=False, index=True)
    source_id = db.Column(db.Integer, nullable=True)
    description = db.Column(db.String(250), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now(), index=True)

    user = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "xpDelta": self.xp_delta,
            "coinDelta": self.coin_delta,
            "balanceXp": self.balance_xp,
            "balanceCoins": self.balance_coins,
            "sourceType": self.source_type,
            "sourceId": self.source_id,
            "description": self.description,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }


class CustomGame(db.Model):
    __tablename__ = "custom_games"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(140), nullable=False)
    game_type = db.Column(db.String(30), nullable=False, index=True)  # 'quiz' | 'word_puzzle' | 'drag_and_drop'
    category = db.Column(db.String(60), nullable=False, default="general")
    description = db.Column(db.String(400), nullable=False, default="")
    config_json = db.Column(db.Text, nullable=False)
    xp_reward = db.Column(db.Integer, nullable=False, default=30)
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())

    def to_dict(self, include_answers=False):
        try:
            config = json.loads(self.config_json or "{}")
        except ValueError:
            config = {}

        if not include_answers and self.game_type == "quiz":
            sanitized_questions = [
                {
                    "prompt": q.get("prompt", ""),
                    "options": q.get("options", []),
                }
                for q in config.get("questions", [])
            ]
            config = {"questions": sanitized_questions}
        elif not include_answers and self.game_type == "drag_and_drop":
            config = {
                "bins": config.get("bins", []),
                "items": [{"name": item.get("name", "")} for item in config.get("items", [])],
            }
        elif not include_answers and self.game_type == "word_puzzle":
            config = {
                "words": [
                    {
                        "length": len(str(w.get("word", ""))),
                        "clue": w.get("clue", ""),
                        "fact": w.get("fact", ""),
                    }
                    for w in config.get("words", [])
                ]
            }

        return {
            "id": self.id,
            "title": self.title,
            "gameType": self.game_type,
            "category": self.category,
            "description": self.description,
            "config": config,
            "xpReward": self.xp_reward,
            "active": self.active,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }
