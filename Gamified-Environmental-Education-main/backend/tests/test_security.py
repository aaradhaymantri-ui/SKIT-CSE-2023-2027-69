import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import requests
import jwt

os.environ.setdefault("DATABASE_URL", "sqlite://")

from app import (
    ACCESS_TOKEN_MINUTES,
    JWT_AUDIENCE,
    JWT_ISSUER,
    app,
    create_access_token,
    db,
    get_security_settings,
    migrate_legacy_accounts,
    set_auth_cookies,
    verify_supabase_email_token,
)
from models import AuthSession, Mission, User


class SecurityTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        with app.app_context():
            db.drop_all()
            db.create_all()
            self.admin = self.create_user(
                "admin@example.test", "admin", "admin", "Class 1", "School A",
                is_super_admin=True,
            )
            self.user = self.create_user(
                "user@example.test", "user", "user", "Class 1", "School A"
            )
            self.other_user = self.create_user(
                "other@example.test", "other", "user", "Class 2", "School B"
            )
            self.mission = Mission(
                title="Save water",
                description="Use less water at home.",
                frequency="daily",
                points=10,
                class_name="Class 1",
                school="School A",
                created_by=self.admin.id,
            )
            db.session.add(self.mission)
            db.session.commit()
            self.admin_id = self.admin.id
            self.user_id = self.user.id
            self.other_user_id = self.other_user.id
            self.mission_id = self.mission.id
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()

    @staticmethod
    def create_user(email, username, role, class_name, school, is_super_admin=False):
        user = User(
            name=username.title(),
            username=username,
            email=email,
            class_name=class_name,
            school=school,
            role=role,
            is_super_admin=is_super_admin,
        )
        user.set_password("correct horse battery staple")
        db.session.add(user)
        db.session.flush()
        return user

    @staticmethod
    def auth_header(user_id):
        with app.app_context():
            user = db.session.get(User, user_id)
        return {
            "Authorization": f"Bearer {create_access_token(user)}"
        }

    def post_signup(self, payload):
        with patch("app.verify_supabase_email_token", return_value=True):
            return self.client.post(
                "/signup",
                headers={"Authorization": "Bearer verified-test-token"},
                json=payload,
            )

    def test_production_requires_long_secret_and_explicit_origins(self):
        with self.assertRaisesRegex(RuntimeError, "SECRET_KEY"):
            get_security_settings({"APP_ENV": "production"})
        with self.assertRaisesRegex(RuntimeError, "CORS_ORIGINS"):
            get_security_settings({
                "APP_ENV": "production",
                "SECRET_KEY": "s" * 32,
            })

    def test_production_security_settings_are_strict_and_disable_debug(self):
        settings = get_security_settings({
            "APP_ENV": "production",
            "FLASK_DEBUG": "1",
            "SECRET_KEY": "s" * 32,
            "CORS_ORIGINS": "https://ecoquest.example",
        })
        self.assertEqual(settings["cors_origins"], ["https://ecoquest.example"])
        self.assertFalse(settings["debug"])
        with self.assertRaisesRegex(RuntimeError, "Invalid CORS origin"):
            get_security_settings({
                "APP_ENV": "production",
                "SECRET_KEY": "s" * 32,
                "CORS_ORIGINS": "*",
            })

    def test_cors_allowlist_allows_frontend_and_rejects_unknown_origin(self):
        allowed = self.client.options(
            "/profile",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            },
        )
        denied = self.client.options(
            "/profile",
            headers={
                "Origin": "https://untrusted.example",
                "Access-Control-Request-Method": "GET",
            },
        )
        self.assertEqual(
            allowed.headers.get("Access-Control-Allow-Origin"),
            "http://localhost:5173",
        )
        self.assertEqual(
            allowed.headers.get("Access-Control-Allow-Credentials"),
            "true",
        )
        self.assertIsNone(denied.headers.get("Access-Control-Allow-Origin"))

    def test_security_headers_are_added(self):
        response = self.client.get("/")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(
            response.headers["Referrer-Policy"],
            "strict-origin-when-cross-origin",
        )

    def test_profile_requires_a_valid_session_payload(self):
        unauthenticated = self.client.get("/profile")
        malformed = self.client.get(
            "/profile",
            headers={"Authorization": "Bearer not.a.valid.jwt"},
        )
        self.assertEqual(unauthenticated.status_code, 401)
        self.assertEqual(malformed.status_code, 401)

    def test_profile_rejects_expired_jwt(self):
        now = datetime.now(timezone.utc)
        expired_token = jwt.encode(
            {
                "sub": str(self.user_id),
                "iat": now - timedelta(minutes=2),
                "exp": now - timedelta(minutes=1),
                "iss": JWT_ISSUER,
                "aud": JWT_AUDIENCE,
            },
            app.config["SECRET_KEY"],
            algorithm="HS256",
        )
        response = self.client.get(
            "/profile",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        self.assertEqual(response.status_code, 401)

    def test_signin_issues_short_lived_jwt_and_httponly_refresh_cookie(self):
        response = self.client.post(
            "/signin",
            headers={"Origin": "http://localhost:5173"},
            json={
                "email": "user@example.test",
                "password": "correct horse battery staple",
            },
        )
        data = response.get_json()
        decoded = jwt.decode(
            data["accessToken"],
            app.config["SECRET_KEY"],
            algorithms=["HS256"],
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
        )
        refresh_cookie = next(
            cookie for cookie in response.headers.getlist("Set-Cookie")
            if cookie.startswith("ecoquest_refresh=")
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(decoded["sub"], str(self.user_id))
        self.assertLessEqual(decoded["exp"] - decoded["iat"], ACCESS_TOKEN_MINUTES * 60)
        self.assertIn("HttpOnly", refresh_cookie)
        self.assertNotIn("refreshToken", data)
        self.assertNotIn("token", data)

    def test_production_auth_cookies_are_secure_httponly_and_samesite(self):
        original_cookie_secure = app.config["COOKIE_SECURE"]
        try:
            app.config["COOKIE_SECURE"] = True
            response = set_auth_cookies(
                app.response_class(), "refresh-placeholder", "csrf-placeholder"
            )
        finally:
            app.config["COOKIE_SECURE"] = original_cookie_secure

        refresh_cookie = next(
            cookie for cookie in response.headers.getlist("Set-Cookie")
            if cookie.startswith("ecoquest_refresh=")
        )
        csrf_cookie = next(
            cookie for cookie in response.headers.getlist("Set-Cookie")
            if cookie.startswith("ecoquest_csrf=")
        )
        self.assertIn("Secure", refresh_cookie)
        self.assertIn("HttpOnly", refresh_cookie)
        self.assertIn("SameSite=Lax", refresh_cookie)
        self.assertIn("Secure", csrf_cookie)
        self.assertNotIn("HttpOnly", csrf_cookie)
        self.assertIn("SameSite=Lax", csrf_cookie)

    def test_signin_rejects_untrusted_origin(self):
        response = self.client.post(
            "/signin",
            headers={"Origin": "https://untrusted.example"},
            json={
                "email": "user@example.test",
                "password": "correct horse battery staple",
            },
        )
        self.assertEqual(response.status_code, 403)

    def test_refresh_rotates_tokens_and_requires_csrf_protection(self):
        signin = self.client.post(
            "/signin",
            headers={"Origin": "http://localhost:5173"},
            json={
                "email": "user@example.test",
                "password": "correct horse battery staple",
            },
        )
        original = signin.get_json()
        old_refresh_cookie = next(
            cookie for cookie in signin.headers.getlist("Set-Cookie")
            if cookie.startswith("ecoquest_refresh=")
        ).split(";", 1)[0].split("=", 1)[1]
        csrf_only = self.client.post(
            "/auth/refresh",
            headers={"Origin": "http://localhost:5173"},
        )
        self.assertEqual(csrf_only.status_code, 403)

        refreshed = self.client.post(
            "/auth/refresh",
            headers={
                "Origin": "http://localhost:5173",
                "X-CSRF-Token": original["csrfToken"],
            },
        )
        rotated = refreshed.get_json()
        self.assertEqual(refreshed.status_code, 200)
        self.assertNotEqual(rotated["accessToken"], original["accessToken"])
        self.assertNotEqual(rotated["csrfToken"], original["csrfToken"])

        stale_csrf = self.client.post(
            "/auth/refresh",
            headers={
                "Origin": "http://localhost:5173",
                "X-CSRF-Token": original["csrfToken"],
            },
        )
        self.assertEqual(stale_csrf.status_code, 403)
        replay_client = app.test_client()
        replay_client.set_cookie("ecoquest_refresh", old_refresh_cookie, path="/auth")
        replay_client.set_cookie("ecoquest_csrf", original["csrfToken"], path="/")
        replay = replay_client.post(
            "/auth/refresh",
            headers={
                "Origin": "http://localhost:5173",
                "X-CSRF-Token": original["csrfToken"],
            },
        )
        self.assertEqual(replay.status_code, 401)

    def test_refresh_rejects_untrusted_origin(self):
        signin = self.client.post(
            "/signin",
            headers={"Origin": "http://localhost:5173"},
            json={
                "email": "user@example.test",
                "password": "correct horse battery staple",
            },
        )
        response = self.client.post(
            "/auth/refresh",
            headers={
                "Origin": "https://untrusted.example",
                "X-CSRF-Token": signin.get_json()["csrfToken"],
            },
        )
        self.assertEqual(response.status_code, 403)

    def test_logout_revokes_refresh_session(self):
        signin = self.client.post(
            "/signin",
            headers={"Origin": "http://localhost:5173"},
            json={
                "email": "user@example.test",
                "password": "correct horse battery staple",
            },
        )
        logout = self.client.post(
            "/auth/logout",
            headers={
                "Origin": "http://localhost:5173",
                "X-CSRF-Token": signin.get_json()["csrfToken"],
            },
        )
        csrf = self.client.get(
            "/auth/csrf",
            headers={"Origin": "http://localhost:5173"},
        )
        with app.app_context():
            self.assertEqual(AuthSession.query.filter_by(revoked_at=None).count(), 0)
        self.assertEqual(logout.status_code, 200)
        self.assertEqual(csrf.status_code, 401)

    def test_legacy_role_routes_are_removed_and_missions_are_for_all_users(self):
        legacy_route = self.client.get(
            "/teacher/missions",
            headers=self.auth_header(self.user_id),
        )
        missions = self.client.get(
            "/missions",
            headers=self.auth_header(self.user_id),
        )
        create_mission = self.client.post(
            "/missions",
            headers=self.auth_header(self.user_id),
            json={},
        )
        self.assertEqual(legacy_route.status_code, 404)
        self.assertEqual(missions.status_code, 200)
        self.assertEqual(len(missions.get_json()["missions"]), 1)
        self.assertEqual(create_mission.status_code, 405)

    def test_legacy_account_migration_preserves_user_data_and_admins(self):
        with app.app_context():
            existing_id = self.user_id
            legacy_user = db.session.get(User, existing_id)
            legacy_user.role = "student"
            legacy_user.username = "retained-handle"
            legacy_user.school = "Retained School"
            legacy_user.class_name = "Retained Class"
            db.session.commit()

            migrate_legacy_accounts()

            migrated = db.session.get(User, existing_id)
            self.assertEqual(migrated.role, "user")
            self.assertEqual(migrated.username, "retained-handle")
            self.assertEqual(migrated.school, "Retained School")
            self.assertEqual(migrated.class_name, "Retained Class")
            original_root_email = app.config["ROOT_ADMIN_EMAIL"]
            try:
                app.config["ROOT_ADMIN_EMAIL"] = migrated.email
                migrated.role = "user"
                migrated.is_super_admin = False
                migrated.is_active = False
                db.session.commit()

                migrate_legacy_accounts()

                self.assertEqual(migrated.role, "admin")
                self.assertTrue(migrated.is_super_admin)
                self.assertTrue(migrated.is_active)
            finally:
                app.config["ROOT_ADMIN_EMAIL"] = original_root_email
            self.assertEqual(
                User.query.filter_by(id=self.admin_id).one().role,
                "admin",
            )

    def test_any_signed_in_user_can_complete_an_existing_mission(self):
        response = self.client.post(
            f"/missions/{self.mission_id}/complete",
            headers=self.auth_header(self.other_user_id),
            json={"reflection": "I saved water by using less today."},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["stats"]["completedCount"], 1)

    def test_admin_uses_normal_login_and_separate_admin_endpoint_is_removed(self):
        admin_login = self.client.post(
            "/signin",
            headers={"Origin": "http://localhost:5173"},
            json={
                "email": "admin@example.test",
                "password": "correct horse battery staple",
            },
        )
        removed_admin_login = self.client.post(
            "/admin/login",
            headers={"Origin": "http://localhost:5173"},
            json={
                "email": "admin@example.test",
                "password": "correct horse battery staple",
            },
        )
        self.assertEqual(admin_login.status_code, 200)
        self.assertEqual(admin_login.get_json()["user"]["role"], "admin")
        self.assertTrue(admin_login.get_json()["user"]["is_super_admin"])
        self.assertEqual(removed_admin_login.status_code, 404)

    def test_admin_user_management_requires_admin_and_preserves_an_admin(self):
        denied = self.client.get(
            "/admin/users",
            headers=self.auth_header(self.user_id),
        )
        allowed = self.client.get(
            "/admin/users",
            headers=self.auth_header(self.admin_id),
        )
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(len(allowed.get_json()["users"]), 3)

        demote_self = self.client.patch(
            f"/admin/users/{self.admin_id}",
            headers=self.auth_header(self.admin_id),
            json={"role": "user"},
        )
        self.assertEqual(demote_self.status_code, 400)
        with app.app_context():
            self.assertEqual(User.query.filter_by(role="admin", is_active=True).count(), 1)

    def test_only_top_level_admin_can_promote_or_demote_accounts(self):
        with app.app_context():
            regular_admin = db.session.get(User, self.user_id)
            regular_admin.role = "admin"
            db.session.commit()

        response = self.client.patch(
            f"/admin/users/{self.other_user_id}",
            headers=self.auth_header(self.user_id),
            json={"role": "admin"},
        )
        self.assertEqual(response.status_code, 403)
        with app.app_context():
            target = db.session.get(User, self.other_user_id)
            self.assertEqual(target.role, "user")

    def test_admin_can_manage_user_status_and_role(self):
        headers = self.auth_header(self.admin_id)
        deactivated = self.client.patch(
            f"/admin/users/{self.user_id}",
            headers=headers,
            json={"is_active": False},
        )
        blocked_login = self.client.post(
            "/signin",
            headers={"Origin": "http://localhost:5173"},
            json={
                "email": "user@example.test",
                "password": "correct horse battery staple",
            },
        )
        reactivated = self.client.patch(
            f"/admin/users/{self.user_id}",
            headers=headers,
            json={"is_active": True},
        )
        promoted = self.client.patch(
            f"/admin/users/{self.user_id}",
            headers=headers,
            json={"role": "admin"},
        )
        normal_login_after_promotion = self.client.post(
            "/signin",
            headers={"Origin": "http://localhost:5173"},
            json={
                "email": "user@example.test",
                "password": "correct horse battery staple",
            },
        )
        self.assertEqual(deactivated.status_code, 200)
        self.assertEqual(blocked_login.status_code, 401)
        self.assertEqual(reactivated.status_code, 200)
        self.assertEqual(promoted.status_code, 200)
        self.assertEqual(normal_login_after_promotion.status_code, 200)
        self.assertEqual(normal_login_after_promotion.get_json()["user"]["role"], "admin")

    def test_admin_cannot_remove_the_last_active_admin(self):
        response = self.client.patch(
            f"/admin/users/{self.admin_id}",
            headers=self.auth_header(self.admin_id),
            json={"is_active": False},
        )
        self.assertEqual(response.status_code, 400)
        with app.app_context():
            self.assertEqual(User.query.filter_by(role="admin", is_active=True).count(), 1)

    def test_signup_cannot_assign_privileged_role_and_generates_username(self):
        payload = {
            "name": "New User",
            "phone": "+919876543210",
            "email": "newuser@example.test",
            "role": "admin",
            "username": "chosen-by-user",
            "password": "a secure password",
        }
        response = self.post_signup(payload)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["user"]["role"], "user")
        self.assertNotIn("username", response.get_json()["user"])
        with app.app_context():
            created = User.query.filter_by(email="newuser@example.test").one()
            self.assertEqual(created.username, "new-user")

    def test_configured_top_level_admin_is_granted_admin_access_after_verified_signup(self):
        previous_email = app.config["ROOT_ADMIN_EMAIL"]
        app.config["ROOT_ADMIN_EMAIL"] = "host@example.test"
        try:
            response = self.post_signup({
                "name": "Host Admin",
                "phone": "+919876543210",
                "email": "host@example.test",
                "password": "a secure password",
            })
        finally:
            app.config["ROOT_ADMIN_EMAIL"] = previous_email

        self.assertEqual(response.status_code, 201)
        account = response.get_json()["user"]
        self.assertEqual(account["role"], "admin")
        self.assertTrue(account["is_super_admin"])

    def test_signup_requires_a_supabase_verified_email_token(self):
        payload = {
            "name": "New User",
            "phone": "+919876543210",
            "email": "newuser@example.test",
            "password": "a secure password",
        }
        missing_token = self.client.post("/signup", json=payload)
        self.assertEqual(missing_token.status_code, 401)

        with patch("app.verify_supabase_email_token", return_value=False):
            invalid_token = self.client.post(
                "/signup",
                headers={"Authorization": "Bearer invalid-token"},
                json=payload,
            )
        self.assertEqual(invalid_token.status_code, 401)

    @patch("app.requests.get")
    def test_supabase_token_verification_matches_confirmed_email(self, mock_get):
        mock_response = mock_get.return_value
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "email": "verified@example.test",
            "email_confirmed_at": "2026-10-22T00:00:00Z",
        }
        with patch.dict(os.environ, {
            "SUPABASE_URL": "https://project.supabase.co/",
            "SUPABASE_ANON_KEY": "public-test-key",
        }):
            verified = verify_supabase_email_token(
                "verified-access-token", "VERIFIED@example.test"
            )
            mismatched = verify_supabase_email_token(
                "verified-access-token", "other@example.test"
            )

        self.assertTrue(verified)
        self.assertFalse(mismatched)
        mock_get.assert_called_with(
            "https://project.supabase.co/auth/v1/user",
            headers={
                "apikey": "public-test-key",
                "Authorization": "Bearer verified-access-token",
            },
            timeout=5,
        )

    def test_signup_accepts_valid_email_after_supabase_verification(self):
        response = self.post_signup({
            "name": "New User",
            "phone": "+919876543210",
            "email": "newuser@example.test",
            "password": "a secure password",
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["message"], "Signup successful.")
        signin = self.client.post(
            "/signin",
            headers={"Origin": "http://localhost:5173"},
            json={"email": "newuser@example.test", "password": "a secure password"},
        )
        self.assertEqual(signin.status_code, 200)
        with app.app_context():
            account = User.query.filter_by(email="newuser@example.test").one()
            self.assertEqual(account.username, "new-user")
            self.assertEqual(account.role, "user")

    def test_signup_rejects_short_passwords(self):
        response = self.post_signup({
            "name": "New User",
            "phone": "+919876543210",
            "email": "newuser@example.test",
            "password": "short",
        })
        self.assertEqual(response.status_code, 400)

    def test_signup_rejects_numeric_names(self):
        response = self.post_signup({
            "name": "123456",
            "phone": "+919876543210",
            "email": "newuser@example.test",
            "password": "a secure password",
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn("valid name", response.get_json()["error"])

    def test_signup_rejects_phone_numbers_that_are_not_indian_e164_mobile_numbers(self):
        for phone in (
            "9876543210",
            "+14155552671",
            "+910987654321",
            "+915987654321",
            "+91987654321",
            "+9198765432100",
            "+91abcdefghij",
        ):
            with self.subTest(phone=phone):
                response = self.post_signup({
                    "name": "New User",
                    "phone": phone,
                    "email": "newuser@example.test",
                    "password": "a secure password",
                })
                self.assertEqual(response.status_code, 400)
                self.assertIn("+91", response.get_json()["error"])

    def test_signup_accepts_valid_indian_mobile_number(self):
        response = self.post_signup({
            "name": "Indian User",
            "phone": "+919876543210",
            "email": "indianuser@example.test",
            "password": "a secure password",
        })
        self.assertEqual(response.status_code, 201)

    def test_signup_rejects_malformed_email_addresses(self):
        for email in (
            "not-an-email",
            "person..name@example.com",
            "person@example..com",
            ".person@example.com",
            "person.@example.com",
            "person@-example.com",
        ):
            with self.subTest(email=email):
                response = self.post_signup({
                    "name": "New User",
                    "phone": "+919876543210",
                    "email": email,
                    "password": "a secure password",
                })
                self.assertEqual(response.status_code, 400)
                self.assertIn("valid email", response.get_json()["error"])

    def test_signup_accepts_standard_email_addresses(self):
        response = self.post_signup({
            "name": "New User",
            "phone": "+919876543210",
            "email": "first.last+tag@example-domain.com",
            "password": "a secure password",
        })
        self.assertEqual(response.status_code, 201)

    def test_signup_rejects_values_longer_than_database_field_limits(self):
        base_payload = {
            "name": "New User",
            "phone": "+919876543210",
            "email": "newuser@example.test",
            "password": "a secure password",
        }
        cases = (
            ("email", "a" * 90 + "@example.com"),
            ("name", "n" * 101),
        )
        for field, value in cases:
            with self.subTest(field=field):
                response = self.post_signup({**base_payload, field: value})
                self.assertEqual(response.status_code, 400)

    def test_signup_rejects_non_object_json(self):
        response = self.client.post("/signup", json=["not", "an", "object"])
        self.assertEqual(response.status_code, 400)

    @patch("app.requests.get", side_effect=requests.RequestException("private upstream detail"))
    def test_dashboard_does_not_expose_upstream_exception(self, _mock_get):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("private upstream detail", response.get_data(as_text=True))

    @patch("app.requests.get", side_effect=requests.RequestException("private upstream detail"))
    def test_chat_reports_upstream_failure_without_details(self, _mock_get):
        response = self.client.post("/chat", json={"message": "How can I save water?"})
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("private upstream detail", response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
