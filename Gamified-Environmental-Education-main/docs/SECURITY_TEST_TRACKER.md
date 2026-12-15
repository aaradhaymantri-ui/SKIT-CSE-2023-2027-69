# EcoQuest Security Test Tracker

Use this checklist to record what has actually been verified. Mark a case **Pass** or **Fail** only after running it; use **Not run** when it still needs verification. For each future run, append a row to the run history with the date, tester, commit, results, and evidence. Never paste tokens, passwords, invitation codes, or other secrets into this document.

## Automated test run

**Latest recorded run:** 2026-12-15
**Command (run from `backend`):** `python -m unittest discover -s tests -v`  
**Result:** 58 passed, 0 failed
**Evidence:** `backend/tests/test_security.py`, `backend/tests/test_quiz.py`, `backend/tests/test_quiz_history.py`, `backend/tests/test_form3a_features.py`, `backend/tests/test_admin_and_security_features.py`, `backend/tests/test_educator_features.py`

| Automated coverage | Result |
|---|---|
| Production requires a strong secret and explicit CORS origins | Pass |
| Production validates the CORS allowlist and disables debug | Pass |
| CORS allows configured origins and rejects unknown origins | Pass |
| Standard security headers are added | Pass |
| Protected profile rejects missing or malformed JWTs | Pass |
| Protected profile rejects expired JWTs | Pass |
| Sign-in issues a short-lived JWT and HttpOnly refresh cookie | Pass |
| Production auth cookies set Secure, HttpOnly, and SameSite=Lax correctly | Pass |
| Sign-in rejects an untrusted origin | Pass |
| Refresh requires CSRF and rotates refresh/access tokens | Pass |
| Refresh rejects an untrusted origin | Pass |
| Logout revokes the refresh session | Pass |
| Signup requires Supabase verification and always creates a regular user | Pass |
| Legacy account migration preserves account data and admin access | Pass |
| User mission access works without legacy class/role checks | Pass |
| Legacy teacher mission API is removed | Pass |
| Admin login is separate from regular user login | Pass |
| Admin user management rejects regular users | Pass |
| Admin can manage user status/role but cannot remove the final active admin | Pass |
| Signup rejects short passwords | Pass |
| Signup rejects non-object JSON | Pass |
| Dashboard upstream errors do not leak details | Pass |
| Chat upstream errors do not leak details | Pass |
| Pillow validation rejects spoofed/mismatched challenge evidence images | Pass |
| Admin CRUD (categories, levels, questions, badges, challenges, facts/tips) requires admin role | Pass |
| Admin user search, filter, sort, and frequently-incorrect question analytics | Pass |
| Progress import (CSV/JSON) and AES-256-GCM encrypted backup export/restore | Pass |
| Teacher Dashboard, Class Dashboard, and Custom Game Creator require admin role and hide answers from players | Pass |
| Student/Teacher portal onboarding (access code vs pending admin approval) and educator role isolation | Pass |
| S5 backup schema inspection, SHA-256 checksum, dry-run `/admin/backup/verify`, tamper rejection, and teacher-role denial on backup routes | Pass |

## Manual/browser checks

These complement automated tests; they are **not** considered covered by the automated pass above. Re-run them after auth/UI changes.
M1–M7 below are historical observations from 2026-10-09, before the role and route cleanup on 2026-10-22; they have not been re-verified against the current UI.

| ID | Check | Status | Run date | Evidence / notes |
|---|---|---|---|---|
| M1 | Sign in through the UI; confirm dashboard opens and no access or refresh token appears in localStorage | Pass | 2026-10-09 | Browser sign-in reached student dashboard; localStorage contained only `currentUser` and `userName`; only CSRF cookie was JavaScript-visible. |
| M2 | Reload the signed-in page; confirm session restores through the refresh cookie | Pass | 2026-10-09 | Reload restored the student dashboard through refresh-cookie session recovery. |
| M3 | Simulate an expired access response; confirm a protected request refreshes and retries successfully | Pass | 2026-10-09 | Browser intercepted the first profile request as 401; auth client refreshed and retried; second request returned 200. |
| M4 | Sign out; confirm the UI returns to guest state and refresh cannot restore the session | Pass | 2026-10-09 | Logout returned browser to `/signin`, cleared localStorage/cookies; `/auth/csrf` returned 401. |
| M5 | Inspect cookie attributes: refresh is HttpOnly and SameSite=Lax; production uses Secure | Pass | 2026-10-09 | Backend Set-Cookie headers verified; production-mode test confirms Secure; browser can see only CSRF cookie, not HttpOnly refresh cookie. |
| M6 | Confirm legacy role-specific dashboards are absent and admin-only routes reject normal users | Not run | — | Replaces the retired teacher/student route check. |
| M7 | Attempt sign-in from an untrusted origin and check API/browser rejection | Pass | 2026-10-09 | Live API returned no CORS allow-origin header for untrusted preflight; automated sign-in/refresh origin tests also pass. |

## Run history

| Date | Tester | Commit / branch | Automated result | Manual cases completed | Evidence / follow-up |
|---|---|---|---|---|---|
| 2026-10-07 | Development run | Working tree | 18 passed, 0 failed | None recorded | Automated run only; manual/browser checks remain. |
| 2026-10-09 | Development run | Working tree | 20 passed, 0 failed | M1–M7 passed | UI login/restore/refresh retry/role redirects/logout and cookie/CORS checks verified; browser retry was verified by intercepting a 401; expired JWT rejection is covered by an automated test. |
| 2026-10-22 | Development run | Working tree | 32 passed, 0 failed | None recorded | Account-role migration, OTP-gated registration, generic missions, separate admin login, and admin user-management permissions verified by automated tests. |
| 2026-12-08 | Development run | `yash` | 49 passed, 0 failed | None recorded | Added and verified Pillow image validation, admin content CRUD, user search/filter/sort, frequently-incorrect question analytics, progress import, and AES-256-GCM encrypted backup export/restore. |
| 2026-12-10 | Development run | `yash` | 53 passed, 0 failed | None recorded | Added and verified Teacher Dashboard, Class Dashboard, mission assignment, and Custom Game Creator (quiz, word puzzle, drag-and-drop) with server-side scoring and ledger integration. |
| 2026-12-15 | Aditya Porwal (`S5 01–10 Dec`) | `yash` | 58 passed, 0 failed | None recorded | Added S5 encrypted backup dry-run verification (`POST /admin/backup/verify`), strict envelope byte-length checks, Pre-Restore verification UI, workflow spec ([ENCRYPTED_BACKUP_WORKFLOW.md](./ENCRYPTED_BACKUP_WORKFLOW.md)), and tamper/role-denial tests; Vite build (`1612` modules) passed. |

## Updating this tracker

1. Run the automated command and record the actual pass/fail totals and date.
2. Perform manual checks in a test environment; never record credentials or token values.
3. Change each manual status only after observing the expected result; include a short note or link to non-sensitive evidence.
4. Append a run-history row. Keep previous rows so regressions and verification history remain visible.
5. Link failures to an issue or follow-up task and leave them marked **Fail** until fixed and retested.
