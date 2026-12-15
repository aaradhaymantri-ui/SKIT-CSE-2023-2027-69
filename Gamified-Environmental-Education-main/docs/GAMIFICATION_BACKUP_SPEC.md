# S5 Gamification Data Backup Specification (`01–10 Dec`)

**Sprint / User Story:** `S5 - Backup, Security & Data` (25% Milestone: *Identified gamification data to include in backups (XP, coins, badges, streaks)*)  
**Role:** Gamification and analytics (XP, coins, badges, streaks, challenges, dashboards, reports)  
**Related Implementation:** [admin_routes.py](file:///c:/EcoQuest/Gamified-Environmental-Education-main/backend/admin_routes.py), [gamification_service.py](file:///c:/EcoQuest/Gamified-Environmental-Education-main/backend/gamification_service.py), [AdminBackupImport.jsx](file:///c:/EcoQuest/Gamified-Environmental-Education-main/frontend/src/components/AdminBackupImport.jsx)

---

## 1. Identified Gamification Data for Backups

| Gamification Domain | Source Database Tables & Columns | Encrypted Snapshot Representation | Restore / Merge Policy |
|---|---|---|---|
| **Experience Points (XP)** | `users.xp`, `reward_transactions.xp_delta` | `users[].xp`, `gamificationSummary.totalXp` | `merge`: keeps `max(current, backup)`; `overwrite`: replaces balance |
| **Eco Coins** | `users.eco_coins`, `reward_transactions.coin_delta` | `users[].ecoCoins`, `gamificationSummary.totalEcoCoins` | `merge`: keeps `max(current, backup)`; `overwrite`: replaces balance |
| **Achievement Badges** | `badges`, `user_badges.badge_id`, `user_badges.awarded_at` | `users[].badgeCodes`, `users[].earnedBadges[]` (`code`, `awardedAt`), `badges[]` | Idempotent upsert by `badge.code` (`user_badges` deduplicated) |
| **Daily Eco Streaks** | `mission_completion.completed_at`, `quiz_attempts.created_at` (`is_daily=True`) | `users[].streak`, `users[].streakActivityDates[]`, `gamificationSummary.activeStreaksCount` | Calculated deterministically from persisted activity dates via `calculate_user_streak()` |
| **Level & Challenge Catalogs** | `user_level_progress`, `challenges`, `quiz_categories`, `eco_facts_tips` | `users[].passedLevels`, `challenges[]`, `categories[]`, `factsTips[]` | Level progress restored idempotently per `(user_id, level_id)` |

## 2. Security & Privacy Exclusions
- Backups are encrypted client-download payloads using `PBKDF2-HMAC-SHA256` (`100_000` iterations) + `AES-256-GCM` with canonical SHA-256 `checksum` verification.
- Credentials and ephemeral auth data (`password_hash`, `recovery_answer_hash`, `backup_code_hash`, `auth_session.*`) are strictly excluded from all snapshots.

## 3. API & Admin Visibility
- `POST /admin/backup/export` exports the encrypted snapshot containing `xp`, `ecoCoins`, `badgeCodes`, `earnedBadges`, `streak`, `streakActivityDates`, and `gamificationSummary`.
- `GET /admin/backup/schema` returns `gamificationBackupFields` alongside the 19-model inventory, rendered in the Admin Panel **Import & Backup** tab.
