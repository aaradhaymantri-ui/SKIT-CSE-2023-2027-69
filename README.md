## 🔄 Changes from Original Plan

The original SRS and planning notes (`project_working_notes.txt`) described a
Django-based application. During development, the stack and scope changed:

| Area | Original plan | Current implementation |
|------|---------------|------------------------|
| Backend | Django | Flask + SQLAlchemy |
| Frontend | Django templates | React + Vite + Tailwind CSS |
| Database | SQLite via Django ORM | SQLite / MySQL via SQLAlchemy; Supabase schema in `supabase_schema.sql` |
| Auth | Django auth, backup-code recovery | JWT with HttpOnly refresh cookie + CSRF |
| Core engagement | 100 quiz levels, Eco Coins | Eco Action Missions, Eco-Points, mini-games |

**Reason for change:** [write your real reason here, e.g. team familiarity with
Flask/React, need for a more interactive frontend for the mini-games.]

**Planned / not yet implemented:** [list honestly, e.g. database-backed quiz
levels, backend quiz scoring, topic-wise analytics.]