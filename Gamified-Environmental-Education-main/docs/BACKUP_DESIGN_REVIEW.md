# S5 Backup Design Review Against Data Models (`01–10 Dec`)

**Sprint / User Story:** `S5 - Backup, Security & Data` (25% Milestone: *Reviewed backup design against the data models*)  
**Reviewer:** Team Lead (Aaradhay Mantri)  
**Target Implementation Scope:** [admin_routes.py](file:///c:/EcoQuest/Gamified-Environmental-Education-main/backend/admin_routes.py) (`BACKUP_FORMAT = "ecoquest-encrypted-backup-v1"`, `encrypt_backup_payload`, `decrypt_backup_payload`, `_build_backup_snapshot`, `_apply_progress_records`, `/admin/backup/export`, `/admin/backup/restore`, `/admin/progress/import`)

---

## 1. Executive Summary

The existing encrypted backup mechanism uses `PBKDF2-HMAC-SHA256+AES-256-GCM` (`100_000` iterations, 16-byte random salt, 12-byte random nonce, and `BACKUP_FORMAT` authenticated as Additional Authenticated Data) to protect exported JSON snapshots.

Reviewing this design against all 19 SQLAlchemy models across [models.py](file:///c:/EcoQuest/Gamified-Environmental-Education-main/backend/models.py), [quiz_models.py](file:///c:/EcoQuest/Gamified-Environmental-Education-main/backend/quiz_models.py), and [gamification_models.py](file:///c:/EcoQuest/Gamified-Environmental-Education-main/backend/gamification_models.py) confirms that cryptographic confidentiality and tampering protection of the ciphertext envelope are solid, while **model coverage**, **schema versioning / plaintext checksum verification**, and **restore idempotency & consistency** have concrete gaps to address across `S5`.

---

## 2. Backup Coverage Matrix (All 19 Data Models)

### 2.1 Core Models (`models.py`)

| Model | Table | Current Backup Status | Design Review Assessment & Target Policy |
| :--- | :--- | :--- | :--- |
| `User` | `users` | **Partial** (`email`, `name`, `xp`, `ecoCoins`) | **Needs non-secret profile expansion**: include `username`, `phone`, `roll_number`, `school`, `class_name`, `role`, `is_active`. **Strictly exclude** `password_hash`, `recovery_answer_hash`, `backup_code_hash`. |
| `Mission` | `mission` | **Missing** | **Include in full backup**: needed so educator/admin-created mission definitions are preserved across restores. |
| `MissionCompletion` | `mission_completion` | **Missing** | **Include in full backup**: preserves student mission progress (`user` email + `mission` key). |
| `AuthSession` | `auth_session` | **Excluded** | **Keep excluded by security design**: active session tokens/refresh state must never be stored in portable backups; restores require fresh login. |

### 2.2 Quiz & Level Progression Models (`quiz_models.py`)

| Model | Table | Current Backup Status | Design Review Assessment & Target Policy |
| :--- | :--- | :--- | :--- |
| `Category` | `quiz_categories` | **Covered** (`c.to_dict()`) | Preserved via category list. Restore must upsert by stable slug/name before `Level` and `QuizQuestion`. |
| `Level` | `quiz_levels` | **Missing** | **Include in full backup**: levels define unlock thresholds, rewards, and category linkage. |
| `QuizQuestion` | `quiz_questions` | **Missing** | **Include in full backup**: required alongside `AnswerOption` so custom/edited question banks survive disaster recovery. |
| `AnswerOption` | `quiz_answer_options` | **Missing** | **Include in full backup**: child options of `QuizQuestion`; restore must preserve correctness flags and option ordering. |
| `UserLevelProgress` | `user_level_progress` | **Partial** (only `passedLevels` numbers) | **Upgrade representation**: currently drops `best_score`, `attempts_count`, and `passed_at`. Retain `passedLevels` for backward-compatible v1 consumers, and plan structured progress records (`levelNumber`, `bestScore`, `attemptsCount`, `passed`, `passedAt`). |
| `QuizSession` | `quiz_sessions` | **Excluded** | **Exclude as ephemeral state**: active in-flight quiz sessions expire naturally and do not belong in durable snapshots. |
| `QuizAttempt` | `quiz_attempts` | **Missing** | **Include in full backup**: powers historical accuracy analytics and topic diagnostics. |
| `QuizQuestionResult` | `quiz_question_results` | **Missing** | **Include in full backup**: required for per-question weak-topic analytics and frequently incorrect question reports. |

### 2.3 Gamification & Custom Game Models (`gamification_models.py`)

| Model | Table | Current Backup Status | Design Review Assessment & Target Policy |
| :--- | :--- | :--- | :--- |
| `Badge` | `badges` | **Covered** (`b.to_dict()`) | Preserved; upsert by `code`. |
| `UserBadge` | `user_badges` | **Covered** (`badgeCodes` per user) | Preserved by badge code list; preserve `awarded_at` metadata in structured export. |
| `Challenge` | `challenges` | **Covered** (`c.to_dict()`) | Preserved; upsert by stable identifier/code. |
| `ChallengeSubmission` | `challenge_submissions` | **Missing** | **Include in full backup** (metadata + review status + points awarded); avoid embedding arbitrary large binary blobs if stored externally. |
| `EcoFactTip` | `eco_facts_tips` | **Covered** (`f.to_dict()`) | Preserved. |
| `RewardTransaction` | `reward_transactions` | **Missing** | **Include in full backup + audit restore adjustments**: full XP/Eco Coin ledger prevents drift between user totals and transaction history. |
| `CustomGame` | `custom_games` | **Missing** | **Include in full backup**: preserves educator/admin custom mini-game definitions. |

---

## 3. Envelope, Security, and Integrity Design Findings

1. **Envelope Cryptography (Verified):**
   - Key derivation: `PBKDF2-HMAC-SHA256` with `100_000` iterations and 16-byte salt.
   - Authenticated encryption: `AES-256-GCM` with 12-byte random nonce and `BACKUP_FORMAT` bound as AAD.
   - Confidentiality check: sensitive user identifiers (such as `email`) and all progress data reside exclusively inside `ciphertext` and must never appear in top-level envelope metadata.

2. **Added in `01–10 Dec` Verification Layer:**
   - **Schema Versioning (`BACKUP_SCHEMA_VERSION = 1`):** Both the encrypted envelope (`schemaVersion`) and decrypted snapshot metadata declare the schema version so `11–20 Dec` model-level export/import migrations can evolve deterministically.
   - **Plaintext SHA-256 Checksum (`checksum`):** Compute `sha256(plaintext)` over canonical JSON (`separators=(",", ":")`, `sort_keys=True`) at encryption time, include `"checksum"` and `"schemaVersion"` on the envelope, and verify the SHA-256 digest on decryption (raising `ValueError` on mismatch while remaining backward-compatible with legacy v1 envelopes that predate `checksum`).
   - **Read-Only Schema Inspection Endpoint (`GET /admin/backup/schema`):** Exposes the reviewed model inventory, covered vs. planned vs. excluded-security tables, and backup format/schema metadata to authenticated admins for verification.

3. **Security Exclusion Policy (Non-Negotiable):**
   - Never export `password_hash`, `recovery_answer_hash`, `backup_code_hash`, `AuthSession` records, backup passphrases, or server environment secrets (`SECRET_KEY`, `DATABASE_URL`).
   - Do not expose user emails or totals in unencrypted envelope fields.

---

## 4. Identified Gaps Scheduled for Next S5 Milestones (`11–31 Dec`)

- **`11–20 Dec` (50% - Integrating backup export/import with models and migrations):**
  - Expand `_build_backup_snapshot()` and restore handlers in dependency order:
    1. `Category` -> `Level` -> `QuizQuestion` -> `AnswerOption`
    2. `Badge`, `Challenge`, `EcoFactTip`, `Mission`, `CustomGame`
    3. `User` (non-secret fields) -> `UserLevelProgress` -> `UserBadge` -> `MissionCompletion` -> `ChallengeSubmission` -> `QuizAttempt` -> `QuizQuestionResult` -> `RewardTransaction`
  - Preserve full `UserLevelProgress` metadata (`best_score`, `attempts_count`, `passed_at`).
- **`21–31 Dec` (75% - Verifying data consistency after restore):**
  - Fix `mode="overwrite"` semantics in `_apply_progress_records()` so overwrite mode reconciles removed levels/badges rather than strictly adding missing rows.
  - Record a `RewardTransaction` audit entry when an admin import/restore mutates a user's `xp` or `eco_coins`.
  - Add round-trip consistency assertions checking foreign keys, counts, XP/coin totals, and idempotent re-restore behavior.
