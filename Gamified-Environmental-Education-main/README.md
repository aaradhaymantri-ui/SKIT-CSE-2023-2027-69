## Topics

![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![Flask](https://img.shields.io/badge/Flask-000000?style=for-the-badge&logo=flask&logoColor=FFFFFF)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=FFFFFF)
![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=000000)
![Gamification](https://img.shields.io/badge/Gamification-FF69B4?style=for-the-badge)
![Education](https://img.shields.io/badge/Education-4B0082?style=for-the-badge)
![Sustainability](https://img.shields.io/badge/Sustainability-228B22?style=for-the-badge)
![Climate Change](https://img.shields.io/badge/Climate_Change-FF4500?style=for-the-badge)
![Waste Management](https://img.shields.io/badge/Waste_Management-808080?style=for-the-badge)
![Renewable Energy](https://img.shields.io/badge/Renewable_Energy-00FF7F?style=for-the-badge)
![Environmental Awareness](https://img.shields.io/badge/Environmental_Awareness-32CD32?style=for-the-badge)
![Educational Games](https://img.shields.io/badge/Educational_Games-1E90FF?style=for-the-badge)
![EdTech](https://img.shields.io/badge/EdTech-FF8C00?style=for-the-badge)


# EcoLearning Platform 🌱

EcoLearning Platform is an interactive sustainability app with environmental dashboards, learning modules, games, missions, and a separate admin panel.

---

## ✨ Key Features

### User Features
- **Personalized Dashboard:** Track Eco-Points, completed missions, badges, and streaks.
- **Interactive Eco-Games Hub:** Play six unique games designed to teach core environmental concepts.  
- **Games Include:**
  - **Waste Sorting Challenge:** Drag-and-drop items into Recyclable, Organic, Electronic, and Hazardous bins.  
  - **Eco Memory Match:** Match environmental causes with effects.  
  - **Green Word Puzzle:** Solve crosswords with environmental clues, revealing fun facts.  
  - **Eco Bubble Pop:** Merge eco-friendly items to create higher-level objects.  
  - **EcoCatchers:** Catch beneficial items while avoiding harmful ones.  
  - **Eco-Popper:** Pop "good" bubbles to score points and learn facts while avoiding "bad" bubbles.  
- **Structured Learning Modules:** Flashcards covering topics like Air Quality, Water Pollution, and Soil Degradation.  
- **Rewarding Profile System:** Showcases earned badges and achievements.  
- **Smart EcoBot Assistant:** A chatbot offering sustainability tips and answering questions.
- **Eco Action Missions:** Complete available daily and weekly real-world actions, submit short reflections, earn Eco-Points, and build a streak.

### Admin Features
- Admins sign in through the normal `/signin` form; successful admin sign-in redirects to the protected `/admin` panel. There is no separate public admin login.
- The host-controlled `ROOT_ADMIN_EMAIL` account is the top-level admin and is the only account that can promote or demote other admins. Other admins may manage regular user account status.
- The top-level admin email defaults to `aaradhaymantri@gmail.com` and can be overridden through the backend environment. A matching existing account is promoted during the non-destructive startup migration; if it does not exist, signing up with that email after Supabase OTP verification creates the top-level admin account.
- The API prevents non-admin access, prevents changes to the top-level admin account, and preserves at least one active admin.
- The admin panel supports user search/filter/sort, challenge submission review, frequently-incorrect question analytics, CRUD management for categories/levels/questions/badges/challenges/facts & tips, CSV/JSON progress import, and PBKDF2-HMAC-SHA256 + AES-256-GCM encrypted backup export/restore (optionally configured with `BACKUP_ENCRYPTION_KEY` or a per-export passphrase). Challenge evidence image uploads are validated with Pillow.
- Admins/educators also have a **Teacher Dashboard** (`/teacher-dashboard`), **Class Dashboard** (`/class-dashboard`), and **Custom Game Creator** (`/game-creator`) to track student support needs, manage class rosters and Eco Action Missions, and build playable quizzes, word puzzles, and drag-and-drop sorting games (playable by students in `/games`).

User signup validates the name, email, and E.164 phone number, sends a six-digit email OTP through Supabase Auth, and creates the account only after email verification. Usernames are generated internally from the user's name and are not required or exposed in account forms. Existing account rows, profile data, mission records, usernames, and admin roles are retained; startup normalizes legacy account roles to either `user` or `admin` without deleting records.

Configure the Supabase email provider and an email template that displays the OTP token (`{{ .Token }}`). Put `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` in the repository-root `.env.local`; Vite and the backend load that file. The backend also accepts `SUPABASE_URL` and `SUPABASE_ANON_KEY` if those are set in its process environment. The frontend key must be the Supabase anon/publishable key, never the service-role key. Protected user and admin routes require sign-in; the profile API returns only the account identified by the signed-in session. Access JWTs live in frontend memory; refresh tokens are rotated, stored server-side as hashes, and sent only in an HttpOnly cookie. No EcoQuest authentication token is stored in local storage.

### Backend security configuration

Run these commands from `backend` in PowerShell for local development. Keep the generated values private; do not commit them. The local CORS defaults allow the Vite development origins on port 5173.

```powershell
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
$env:SUPABASE_URL = "https://your-project.supabase.co"
$env:SUPABASE_ANON_KEY = "your-supabase-anon-key"
python app.py
```

Set `APP_ENV=production`, `SECRET_KEY` (at least 32 characters), and `CORS_ORIGINS` (a comma-separated list of exact trusted frontend origins) in the production environment. Production startup fails if the secret or CORS allowlist is missing; do not enable Flask debug mode in production. Production authentication cookies are Secure and require HTTPS. Preserve at least one active admin account; admin management enforces this. The frontend can be pointed at a different API origin with `VITE_API_URL`; the API origin must be listed in `CORS_ORIGINS`.
Set `ROOT_ADMIN_EMAIL` on the backend host to control which verified email receives top-level admin access. Its default is `aaradhaymantri@gmail.com`; only the host should change this value. To activate the default account, sign up with that email and verify it through the configured Supabase OTP flow, or restart the backend if that account already exists.

Create repository-root `.env.local` with `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`, then restart Vite and the backend after changing environment values. Keep `.env.local` private and uncommitted. Configure these Supabase values before enabling signup.

Access JWTs expire after 10 minutes. The refresh cookie has a 30-day maximum lifetime and is rotated on use; logout revokes the server-side refresh session. Refresh and logout requests require an allowlisted `Origin` and a CSRF token. Existing users may need to sign in again after upgrading because the old bearer-token sessions are not migrated.

Run backend security tests from `backend`:

```powershell
python -m unittest discover -s tests -v
```

Use the [security test tracker](./docs/SECURITY_TEST_TRACKER.md) to record automated results and manual/browser checks over time.

---

## 🗓️ Six-Week Delivery Plan

The [six-week sprint plan](./docs/SIX_WEEK_SPRINT_PLAN.md) is retained as historical planning material from the previous role-based product scope; teacher/student milestones no longer describe the active app.

---

## 🛠️ Technology Stack

- **Frontend:** React, Tailwind CSS, PostCSS  
- **Backend:** Flask, SQLAlchemy  
- **Database:** SQLite, MySQL  

---

## 🚀 Getting Started

Follow these steps to set up the project locally.

### Prerequisites
- Node.js & npm (for frontend)  
- Python & pip (for backend)  
- Git

Open two PowerShell terminals from the project root. Configure the backend and Supabase environment variables described above before running the API:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

In the second terminal:

```powershell
cd frontend
npm install
npm run dev
```

The Vite development server prints the local frontend URL. All accounts sign in at `/signin`; admins are redirected to `/admin` after authentication.