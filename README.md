# EcoLearning Platform 🌱

EcoLearning Platform (EcoQuest) is an interactive educational web app for students and teachers. It connects theory with practice through eco missions, quizzes, mini-games and dashboards.

---

## ✨ Key Features

### For Students
- **Dashboard:** Track Eco-Points, completed missions, badges and rank.
- **Eco Action Missions:** Complete real-world eco tasks and earn points and streaks.
- **Quiz:** Server-scored environmental quizzes with randomized questions.
- **Eco-Games Hub:** Waste Sorting Challenge, Eco Memory Match, Green Word Puzzle, Eco Bubble Pop, EcoCatchers, Eco-Popper.
- **Learning Modules:** Flashcards on Air Quality, Water Pollution, Soil Degradation and more.
- **Leaderboard and Profile:** Rankings and earned achievements.
- **EcoBot Assistant:** Chatbot for sustainability tips.

### For Teachers / Admins
- **Environmental Dashboard:** AQI, temperature, humidity and CO₂ metrics.
- **Class Dashboard:** Monitor student progress.
- **Custom Game Creator:** Build quizzes, word puzzles and drag-and-drop activities.

> Note: some features above are in progress. See "Planned / not yet implemented" below.

---

## 🛠️ Technology Stack

| Layer | Technology |
|-------|------------|
| Frontend | React, Vite, Tailwind CSS |
| Backend | Flask, SQLAlchemy |
| Database | SQLite / MySQL (SQLAlchemy); Supabase schema in `supabase_schema.sql` |
| Auth | JWT, HttpOnly refresh cookie, CSRF protection |

---

## 🚀 Getting Started

### Prerequisites
- Node.js and npm
- Python and pip
- Git

### Setup
```bash
git clone https://github.com/aaradhaymantri-ui/SKIT-CSE-2023-2027-69.git
cd SKIT-CSE-2023-2027-69
copy .env.example .env        # then fill in your values

cd Gamified-Environmental-Education-main/backend
pip install -r requirements.txt
python seed_quiz.py           # loads quiz questions
python app.py                 # starts the Flask backend

# in a second terminal, from Gamified-Environmental-Education-main/frontend
npm install
npm run dev
```

On Windows you can also use `START_ECOQUEST.bat` and `RUN_ALL.bat`.

---

## 🧠 Quiz Module

- `GET /quiz/questions?category=&limit=` returns randomized questions. Correct answers are never sent to the browser.
- `POST /quiz/submit` scores answers on the server, stores a `QuizAttempt` and awards Eco-Points.
- Questions are loaded with `python seed_quiz.py`.

---

## 🔄 Changes from Original Plan

The original SRS and planning notes (`project_working_notes.txt`) described a Django-based application. During development the stack and scope changed:

| Area | Original plan | Current implementation |
|------|---------------|------------------------|
| Backend | Django | Flask + SQLAlchemy |
| Frontend | Django templates | React + Vite + Tailwind CSS |
| Database | SQLite via Django ORM | SQLite / MySQL via SQLAlchemy; Supabase schema in `supabase_schema.sql` |
| Auth | Django auth, backup-code recovery | JWT with HttpOnly refresh cookie + CSRF |
| Core engagement | 100 quiz levels, Eco Coins | Eco Action Missions, Eco-Points, mini-games |

**Reason for change:** Flask with SQLAlchemy kept the backend API lightweight for React/Vite mini-games, interactive dashboards, and Supabase email OTP integration.

**Planned / not yet implemented:** Multi-level quiz progression (100 levels), automated badge unlocking in the web app, backup-code password recovery, and topic-wise analytics reports.
