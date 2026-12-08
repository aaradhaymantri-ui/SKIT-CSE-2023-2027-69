# EcoQuest Gamification & Analytics Specification

## 1. XP, Eco Coin, and Transaction Rules
- **User balances:** Stored on `users.xp` and `users.eco_coins`.
- **Audit ledger:** Every XP/Eco Coin grant is recorded in `reward_transactions` (`RewardTransaction`) with `xp_delta`, `coin_delta`, `balance_xp`, `balance_coins`, `source_type` (`quiz`, `daily_quiz`, `challenge`, `mission`), `source_id`, `description`, and `created_at`.
- **Level quizzes:**
  - Per correct answer: `difficulty_weight` XP (10–25 depending on level theme) and `2` Eco Coins.
  - First-time level pass (`>= 60%`): level completion bonus (`40–100` XP and `10–30` Eco Coins) and unlocks `level_number + 1`.
- **Daily quiz:**
  - Deterministic 10-question set per `(user_id, utc_date)` once per day.
  - Passing (`>= 60%`) adds `+30` XP and `+10` Eco Coins bonus and increments the user's daily streak.
- **Eco challenges (`C01`–`C52`):**
  - 52 active real-world challenges across all 10 sustainability categories with optional local evidence upload (`.jpg`, `.jpeg`, `.png`, `.webp`, `.pdf` up to 2 MB).
  - Admin approval idempotently awards each challenge's `xp_reward` (40–90 XP) and `coin_reward` (15–40 Eco Coins).
- **Eco missions:**
  - Daily/weekly reflections award `mission.points` XP and `max(5, points // 5)` Eco Coins.

## 2. Badges & Streak Rules (`B01`–`B32`)
- **32 badges** evaluated idempotently via `evaluate_and_award_badges()` covering:
  - Level milestones (`levels_passed`, `levels_passed_80`, `perfect_score`, `comeback_pass`, `total_quizzes`)
  - Daily quiz & streaks (`daily_quizzes`, `streak_days`, `night_quiz`, `early_quiz`)
  - Challenge volume & all 10 category-specific challenge tracks (`challenges_approved`, `water_challenges`, `waste_challenges`, `energy_challenges`, `climate_challenges`, `air_challenges`, `biodiversity_challenges`, `lifestyle_challenges`, `pollution_challenges`, `mobility_challenges`, `circular_challenges`)
  - Mission and currency milestones (`missions_completed`, `eco_coins`, `xp_total`)

## 3. Quiz Results & Eco-Facts
- `POST /quiz/sessions/<id>/submit` returns per-question `explanation` items in `breakdown` plus category-matched `ecoFact` and `ecoFacts` takeaways displayed on the result screen (`QuizPage.jsx`).

## 4. Analytics, Weak-Topic Detection & Report Formats
- `GET /analytics/me` aggregates topic-wise attempts, accuracy, average/best score, and pass count, flags weak topics (`accuracy < 70%`), and generates `revisionRecommendations` linking each weak topic to a flashcard deck, next unpassed quiz level, and suggested eco challenge.
- `GET /analytics/export?format=csv|xlsx|pdf|json` exports student-scoped (for regular users) or platform-wide (for admins) reports in **CSV**, **Excel (`.xlsx`)**, **PDF (`.pdf`)**, and **JSON**.
