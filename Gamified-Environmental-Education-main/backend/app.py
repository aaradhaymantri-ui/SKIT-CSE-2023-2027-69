# app.py
from datetime import datetime, timedelta
from datetime import timezone
import hashlib
import hmac
import os
import re
import requests
import secrets
import urllib.parse
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from flask import Flask, g, request, jsonify
from flask_cors import CORS
from sqlalchemy import inspect, or_, text
from sqlalchemy.exc import IntegrityError
import jwt
from admin_routes import admin_bp
from auth_helpers import JWT_AUDIENCE, JWT_ISSUER, require_authenticated_user
from educator_routes import educator_bp
from models import db, AuthSession, Mission, MissionCompletion, User
import gamification_models  # noqa: F401
import quiz_models  # noqa: F401
from analytics_routes import analytics_bp
from gamification_routes import gamification_bp
from gamification_service import award_xp_and_coins, calculate_user_streak, evaluate_and_award_badges
from quiz_routes import quiz_bp

load_dotenv(os.path.join(os.path.dirname(__file__), ".env.local"))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env.local"))


def get_security_settings(environ=None):
    environ = environ if environ is not None else os.environ
    deployment_env = (
        environ.get("APP_ENV")
        or environ.get("FLASK_ENV")
        or environ.get("ENVIRONMENT")
        or "development"
    ).strip().lower()
    is_production = deployment_env == "production"
    secret_key = environ.get("SECRET_KEY")
    configured_origins = environ.get("CORS_ORIGINS", "")
    cors_origins = [
        origin.strip().rstrip("/")
        for origin in configured_origins.split(",")
        if origin.strip()
    ]

    if is_production and (not secret_key or len(secret_key) < 32):
        raise RuntimeError("Production requires a SECRET_KEY of at least 32 characters")
    if not secret_key:
        secret_key = secrets.token_urlsafe(32)
    if is_production and not cors_origins:
        raise RuntimeError("Production requires an explicit CORS_ORIGINS allowlist")
    if not cors_origins:
        cors_origins = [
            f"http://{host}:{port}"
            for port in range(5173, 5180)
            for host in ("localhost", "127.0.0.1")
        ]

    for origin in cors_origins:
        parsed_origin = urllib.parse.urlsplit(origin)
        if (
            parsed_origin.scheme not in ("http", "https")
            or not parsed_origin.netloc
            or parsed_origin.path
            or parsed_origin.query
            or parsed_origin.fragment
            or parsed_origin.username
            or parsed_origin.password
        ):
            raise RuntimeError(f"Invalid CORS origin: {origin}")

    return {
        "secret_key": secret_key,
        "cors_origins": cors_origins,
        "debug": environ.get("FLASK_DEBUG") == "1" and not is_production,
        "cookie_secure": is_production,
    }


security_settings = get_security_settings()
app = Flask(__name__)
app.register_blueprint(quiz_bp)
app.register_blueprint(gamification_bp)
app.register_blueprint(analytics_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(educator_bp)
app.config["SECRET_KEY"] = security_settings["secret_key"]
app.config["DEBUG"] = security_settings["debug"]
app.config["COOKIE_SECURE"] = security_settings["cookie_secure"]
app.config["CORS_ORIGINS"] = security_settings["cors_origins"]
app.config["ROOT_ADMIN_EMAIL"] = os.environ.get(
    "ROOT_ADMIN_EMAIL", "aaradhaymantri@gmail.com"
).strip().lower()
app.config["TEACHER_ACCESS_CODE"] = os.environ.get("TEACHER_ACCESS_CODE", "").strip()
if not app.config["ROOT_ADMIN_EMAIL"]:
    raise RuntimeError("ROOT_ADMIN_EMAIL must be configured")
CORS(
    app,
    resources={
        r"/*": {
            "origins": security_settings["cors_origins"],
            "supports_credentials": True,
            "allow_headers": ["Content-Type", "Authorization", "X-CSRF-Token"],
            "methods": ["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        }
    },
)


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


def verify_supabase_email_token(access_token, expected_email):
    supabase_url = (
        os.environ.get("SUPABASE_URL") or os.environ.get("VITE_SUPABASE_URL", "")
    ).rstrip("/")
    supabase_anon_key = (
        os.environ.get("SUPABASE_ANON_KEY")
        or os.environ.get("VITE_SUPABASE_ANON_KEY", "")
    )
    if not supabase_url or not supabase_anon_key:
        raise RuntimeError("Supabase signup verification is not configured")

    response = requests.get(
        f"{supabase_url}/auth/v1/user",
        headers={
            "apikey": supabase_anon_key,
            "Authorization": f"Bearer {access_token}",
        },
        timeout=5,
    )
    if response.status_code != 200:
        response.raise_for_status()
        return False

    user = response.json()
    return (
        isinstance(user, dict)
        and isinstance(user.get("email"), str)
        and user["email"].strip().lower() == expected_email.strip().lower()
        and bool(user.get("email_confirmed_at"))
    )


def hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def derive_csrf_token(session_id, refresh_secret):
    message = f"{session_id}.{refresh_secret}".encode("utf-8")
    return hmac.new(
        app.config["SECRET_KEY"].encode("utf-8")
        if isinstance(app.config["SECRET_KEY"], str)
        else app.config["SECRET_KEY"],
        message,
        hashlib.sha256,
    ).hexdigest()


def create_access_token(user):
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user.id),
            "iat": now,
            "exp": now + timedelta(minutes=ACCESS_TOKEN_MINUTES),
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
            "jti": secrets.token_urlsafe(16),
        },
        app.config["SECRET_KEY"],
        algorithm="HS256",
    )


def set_auth_cookies(response, refresh_cookie, csrf_token):
    cookie_options = {
        "secure": app.config["COOKIE_SECURE"],
        "samesite": "Lax",
    }
    response.set_cookie(
        REFRESH_COOKIE_NAME,
        refresh_cookie,
        max_age=REFRESH_TOKEN_DAYS * 24 * 60 * 60,
        httponly=True,
        path="/auth",
        **cookie_options,
    )
    response.set_cookie(
        "ecoquest_csrf",
        csrf_token,
        max_age=REFRESH_TOKEN_DAYS * 24 * 60 * 60,
        httponly=False,
        path="/",
        **cookie_options,
    )
    return response


def clear_auth_cookies(response):
    response.delete_cookie(
        REFRESH_COOKIE_NAME,
        path="/auth",
        secure=app.config["COOKIE_SECURE"],
        httponly=True,
        samesite="Lax",
    )
    response.delete_cookie(
        "ecoquest_csrf",
        path="/",
        secure=app.config["COOKIE_SECURE"],
        samesite="Lax",
    )
    return response


def request_origin_is_allowed():
    origin = request.headers.get("Origin", "").rstrip("/")
    return origin in app.config["CORS_ORIGINS"]


def csrf_request_is_valid(session):
    supplied_csrf = request.headers.get("X-CSRF-Token", "")
    cookie_csrf = request.cookies.get("ecoquest_csrf", "")
    return (
        request_origin_is_allowed()
        and supplied_csrf
        and cookie_csrf
        and hmac.compare_digest(supplied_csrf, cookie_csrf)
        and hmac.compare_digest(hash_token(supplied_csrf), session.csrf_token_hash)
    )


def get_refresh_session():
    refresh_cookie = request.cookies.get(REFRESH_COOKIE_NAME, "")
    session_id, separator, refresh_secret = refresh_cookie.partition(".")
    if not separator or not session_id or not refresh_secret:
        return None, None
    session = db.session.get(AuthSession, session_id)
    if (
        not session
        or session.revoked_at is not None
        or session.expires_at <= datetime.utcnow()
        or not hmac.compare_digest(
            hash_token(refresh_secret), session.refresh_token_hash
        )
    ):
        return None, None
    return session, refresh_secret


def create_refresh_session(user):
    now = datetime.utcnow()
    session_id = secrets.token_urlsafe(24)
    refresh_secret = secrets.token_urlsafe(48)
    csrf_token = derive_csrf_token(session_id, refresh_secret)
    session = AuthSession(
        id=session_id,
        user_id=user.id,
        refresh_token_hash=hash_token(refresh_secret),
        csrf_token_hash=hash_token(csrf_token),
        expires_at=now + timedelta(days=REFRESH_TOKEN_DAYS),
    )
    db.session.add(session)
    db.session.commit()
    return f"{session_id}.{refresh_secret}", csrf_token


JWT_ISSUER = "ecoquest-api"
JWT_AUDIENCE = "ecoquest-client"
ACCESS_TOKEN_MINUTES = 10
REFRESH_TOKEN_DAYS = 30
REFRESH_COOKIE_NAME = "ecoquest_refresh"

def format_database_url(url: str) -> str:
    """Format and sanitize database URL for SQLAlchemy and Supabase PostgreSQL."""
    if not url:
        return url
    url = url.strip()

    # Pattern to extract credentials, handling bracketed passwords [mypassword] and special chars like '@'
    pattern = r'^(postgresql(?:\+psycopg2)?|postgres)://([^:]+):(?:\[(.*?)\]|(.*?))@([^/@]+(?::\d+)?)(/.*)?$'
    match = re.match(pattern, url)
    if match:
        _, user, bp, np, host, path = match.groups()
        password = bp if bp is not None else (np or '')
        # URL encode password to handle special characters like '@', '#', etc.
        encoded_password = urllib.parse.quote_plus(password)
        clean_path = path or '/postgres'
        return f'postgresql+psycopg2://{user}:{encoded_password}@{host}{clean_path}'

    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif url.startswith("postgresql://") and not url.startswith("postgresql+"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)

    return url

# --- DATABASE CONFIGURATION ---
default_sqlite_uri = 'sqlite:///users.db'
raw_db_uri = os.getenv('DATABASE_URL', '').strip()

# Check if a custom DATABASE_URL is configured (e.g., Supabase PostgreSQL)
if raw_db_uri and 'YOUR_PASSWORD' not in raw_db_uri and 'YOUR_PROJECT_ID' not in raw_db_uri:
    db_uri = format_database_url(raw_db_uri)
    print(f"[*] Configured Supabase / PostgreSQL database.")
else:
    db_uri = default_sqlite_uri
    if raw_db_uri:
        print("[*] Notice: DATABASE_URL contains placeholder values. Falling back to local SQLite.")
        print("[*] To connect to Supabase, update DATABASE_URL in your .env with your actual Supabase credentials.")
    else:
        print("[*] No DATABASE_URL specified. Using default local SQLite database.")

app.config['SQLALCHEMY_DATABASE_URI'] = db_uri
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize the database with the app
db.init_app(app)

def migrate_legacy_accounts():
    user_columns = {column["name"] for column in inspect(db.engine).get_columns(User.__tablename__)}
    user_table = db.engine.dialect.identifier_preparer.quote(User.__tablename__)
    if "role" not in user_columns:
        db.session.execute(text(
            f"ALTER TABLE {user_table} ADD COLUMN role VARCHAR(20) NOT NULL DEFAULT 'user'"
        ))
    if "account_type" not in user_columns:
        db.session.execute(text(
            f"ALTER TABLE {user_table} ADD COLUMN account_type VARCHAR(20) NOT NULL DEFAULT 'student'"
        ))
    if "teacher_status" not in user_columns:
        db.session.execute(text(
            f"ALTER TABLE {user_table} ADD COLUMN teacher_status VARCHAR(20) NOT NULL DEFAULT 'none'"
        ))
    if "username" not in user_columns:
        db.session.execute(text(
            f"ALTER TABLE {user_table} ADD COLUMN username VARCHAR(50)"
        ))
    if "is_active" not in user_columns:
        db.session.execute(text(
            f"ALTER TABLE {user_table} ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1"
        ))
    if "is_super_admin" not in user_columns:
        db.session.execute(text(
            f"ALTER TABLE {user_table} ADD COLUMN is_super_admin BOOLEAN NOT NULL DEFAULT 0"
        ))
    if "xp" not in user_columns:
        db.session.execute(text(
            f"ALTER TABLE {user_table} ADD COLUMN xp INTEGER NOT NULL DEFAULT 0"
        ))
    if "eco_coins" not in user_columns:
        db.session.execute(text(
            f"ALTER TABLE {user_table} ADD COLUMN eco_coins INTEGER NOT NULL DEFAULT 0"
        ))
    if "recovery_question" not in user_columns:
        db.session.execute(text(
            f"ALTER TABLE {user_table} ADD COLUMN recovery_question VARCHAR(200)"
        ))
    if "recovery_answer_hash" not in user_columns:
        db.session.execute(text(
            f"ALTER TABLE {user_table} ADD COLUMN recovery_answer_hash VARCHAR(256)"
        ))
    if "backup_code_hash" not in user_columns:
        db.session.execute(text(
            f"ALTER TABLE {user_table} ADD COLUMN backup_code_hash VARCHAR(256)"
        ))

    inspector = inspect(db.engine)
    if inspector.has_table("quiz_questions"):
        qq_cols = {c["name"] for c in inspector.get_columns("quiz_questions")}
        for col_name, col_ddl in (
            ("category_id", "INTEGER"),
            ("level_id", "INTEGER"),
            ("difficulty_weight", "INTEGER NOT NULL DEFAULT 10"),
            ("explanation", "VARCHAR(400)"),
        ):
            if col_name not in qq_cols:
                db.session.execute(text(f"ALTER TABLE quiz_questions ADD COLUMN {col_name} {col_ddl}"))

    if inspector.has_table("quiz_attempts"):
        qa_cols = {c["name"] for c in inspector.get_columns("quiz_attempts")}
        for col_name, col_ddl in (
            ("level_id", "INTEGER"),
            ("session_id", "INTEGER"),
            ("score_percentage", "INTEGER NOT NULL DEFAULT 0"),
            ("passed", "BOOLEAN NOT NULL DEFAULT 0"),
            ("is_daily", "BOOLEAN NOT NULL DEFAULT 0"),
            ("xp_earned", "INTEGER NOT NULL DEFAULT 0"),
            ("coins_earned", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if col_name not in qa_cols:
                db.session.execute(text(f"ALTER TABLE quiz_attempts ADD COLUMN {col_name} {col_ddl}"))

    db.session.commit()
    for user in User.query.all():
        if user.role not in ("user", "teacher", "admin"):
            user.role = "user"
        if user.email.strip().lower() == app.config["ROOT_ADMIN_EMAIL"]:
            user.role = "admin"
            user.is_active = True
            user.is_super_admin = True
        if user.role in ("teacher", "admin"):
            user.account_type = "teacher"
            user.teacher_status = "approved"
        else:
            if user.account_type not in ("student", "teacher"):
                user.account_type = "student"
            if user.teacher_status not in ("none", "pending", "approved", "rejected"):
                user.teacher_status = "pending" if user.account_type == "teacher" else "none"
        if not user.username or not user.username.strip():
            user.auto_username()
        if user.is_active is None:
            user.is_active = True
    db.session.commit()


# Create database tables and migrate existing accounts without dropping records.
with app.app_context():
    db.create_all()
    migrate_legacy_accounts()

# --- CONFIGURATION ---
LAT = 12.9716   # Bangalore
LON = 77.5946

# --- ROUTES ---


@app.route('/', methods=['GET'])
def dashboard():
    """Real-time Weather + AQI via Open-Meteo (free, no key)."""
    try:
        weather_url = (
            f"https://api.open-meteo.com/v1/forecast"
            f"?latitude={LAT}&longitude={LON}"
            f"&current=temperature_2m,relative_humidity_2m"
        )
        weather_response = requests.get(weather_url, timeout=5)
        weather_response.raise_for_status()
        w_res = weather_response.json()
        if not isinstance(w_res, dict) or not isinstance(w_res.get("current"), dict):
            raise ValueError("Weather response has an invalid shape")
        temp = w_res.get('current', {}).get('temperature_2m', 'N/A')
        hum = w_res.get('current', {}).get('relative_humidity_2m', 'N/A')

        aqi_url = (
            f"https://air-quality-api.open-meteo.com/v1/air-quality"
            f"?latitude={LAT}&longitude={LON}&current=european_aqi"
        )
        aqi_response = requests.get(aqi_url, timeout=5)
        aqi_response.raise_for_status()
        a_res = aqi_response.json()
        if not isinstance(a_res, dict) or not isinstance(a_res.get("current"), dict):
            raise ValueError("Air quality response has an invalid shape")
        aqi = a_res.get('current', {}).get('european_aqi', 'N/A')

        return jsonify({
            "temperature": temp,
            "humidity": hum,
            "aqi": aqi,
            "location": "Bangalore"
        })
    except (requests.RequestException, ValueError):
        app.logger.exception("Failed to retrieve environmental dashboard data")
        return jsonify({"error": "Failed to retrieve environmental data"}), 502


@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint that reports database connection status."""
    is_supabase = "postgresql" in app.config['SQLALCHEMY_DATABASE_URI']
    return jsonify({
        "status": "healthy",
        "database_type": "Supabase (PostgreSQL)" if is_supabase else "SQLite (Local)",
        "configured": is_supabase
    }), 200


@app.route('/signup', methods=['POST'])
def signup():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "No data provided"}), 400
    authorization = request.headers.get("Authorization", "")
    scheme, separator, access_token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not separator or not access_token.strip():
        return jsonify({"error": "Verify your email before creating an account"}), 401

    name = data.get("name")
    phone = data.get("phone")
    email = data.get("email")

    if not isinstance(name, str) or not name.strip():
        return jsonify({"error": "Name is required"}), 400
    name = " ".join(name.split())
    if len(name) > 100 or not re.fullmatch(
        r"[^\W\d_]+(?:[ '\u2019.-][^\W\d_]+)*", name, re.UNICODE
    ):
        return jsonify({"error": "Enter a valid name using letters and name separators only"}), 400
    if not isinstance(phone, str) or not re.fullmatch(r"\+91[6-9][0-9]{9}", phone):
        return jsonify({"error": "Phone number must be a valid Indian mobile number in +91 format"}), 400
    if not isinstance(email, str) or not email.strip():
        return jsonify({"error": "Email is required"}), 400
    email = email.strip().lower()
    email_pattern = (
        r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+"
        r"(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*@"
        r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
        r"[A-Za-z](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    )
    if len(email) > 100 or not re.fullmatch(email_pattern, email):
        return jsonify({"error": "Enter a valid email address"}), 400
    try:
        if not verify_supabase_email_token(access_token.strip(), email):
            return jsonify({"error": "Verify this email address before signing up"}), 401
    except (requests.RequestException, RuntimeError, ValueError):
        app.logger.exception("Unable to verify signup email with Supabase")
        return jsonify({"error": "Email verification service is unavailable"}), 503

    account_type = data.get("accountType", "student")
    if not isinstance(account_type, str) or account_type.strip().lower() not in ("student", "teacher"):
        return jsonify({"error": "Account type must be student or teacher"}), 400
    account_type = account_type.strip().lower()
    teacher_code = data.get("teacherCode", "")
    if teacher_code is not None and not isinstance(teacher_code, str):
        return jsonify({"error": "Teacher access code must be text"}), 400
    teacher_code = (teacher_code or "").strip()

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email already exists"}), 409

    is_root_admin = email == app.config["ROOT_ADMIN_EMAIL"]
    if is_root_admin:
        assigned_role = "admin"
        assigned_account_type = "teacher"
        assigned_teacher_status = "approved"
    elif account_type == "teacher":
        assigned_account_type = "teacher"
        configured_code = (app.config.get("TEACHER_ACCESS_CODE") or os.environ.get("TEACHER_ACCESS_CODE", "")).strip()
        if teacher_code:
            if not configured_code or not hmac.compare_digest(teacher_code, configured_code):
                return jsonify({
                    "error": "Invalid teacher access code. Leave the code blank to request admin approval, or enter a valid code."
                }), 403
            assigned_role = "teacher"
            assigned_teacher_status = "approved"
        else:
            assigned_role = "user"
            assigned_teacher_status = "pending"
    else:
        assigned_role = "user"
        assigned_account_type = "student"
        assigned_teacher_status = "none"

    new_user = User(
        name=name,
        phone=phone,
        email=email,
        role=assigned_role,
        account_type=assigned_account_type,
        teacher_status=assigned_teacher_status,
        is_active=True,
        is_super_admin=is_root_admin,
    )
    new_user.auto_username()


    # Ensure password is provided before hashing
    password = data.get('password')
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        return jsonify({"error": "Password must be between 8 and 128 characters"}), 400
    new_user.set_password(password)
    db.session.add(new_user)
    db.session.commit()
    signup_message = (
        "Signup successful. Your teacher account is pending admin approval."
        if assigned_account_type == "teacher" and assigned_teacher_status == "pending"
        else "Signup successful."
    )
    return jsonify({
        "message": signup_message,
        "user": new_user.to_dict(),
    }), 201


@app.route('/signin', methods=['POST'])
def signin():
    if not request_origin_is_allowed():
        return jsonify({"error": "Untrusted request origin"}), 403
    data = request.get_json(silent=True)
    if (not isinstance(data, dict) or not isinstance(data.get("email"), str)
            or not data.get("email").strip()
            or not isinstance(data.get("password"), str)
            or not data.get("password")):
        return jsonify({"error": "Email and password are required"}), 400

    portal = data.get("portal")
    if portal is not None:
        if not isinstance(portal, str) or portal.strip().lower() not in ("student", "teacher"):
            return jsonify({"error": "Sign-in option must be student or teacher"}), 400
        portal = portal.strip().lower()

    user = User.query.filter_by(email=data.get("email").strip().lower()).first()

    if user and user.is_active and user.check_password(data.get("password")):
        if portal == "teacher" and user.role not in ("teacher", "admin"):
            if user.account_type == "teacher" and user.teacher_status == "pending":
                return jsonify({
                    "error": "Your teacher account is pending admin approval. Select Student to sign in for now, or wait for approval."
                }), 403
            if user.account_type == "teacher" and user.teacher_status == "rejected":
                return jsonify({
                    "error": "Your teacher access request was declined. Select Student to sign in or contact an admin."
                }), 403
            return jsonify({"error": "This account is registered as a Student. Select Student to sign in."}), 403
        if portal == "student" and user.role in ("teacher", "admin"):
            return jsonify({"error": "This account is registered as a Teacher/Admin. Select Teacher to sign in."}), 403

        refresh_cookie, csrf_token = create_refresh_session(user)
        response = jsonify({
            "message": "Signin successful",
            "user": user.to_dict(),
            "accessToken": create_access_token(user),
            "csrfToken": csrf_token,
        })
        return set_auth_cookies(response, refresh_cookie, csrf_token), 200
    
    return jsonify({"error": "Invalid email or password"}), 401


@app.route('/admin/users', methods=['GET'])
@require_authenticated_user
def admin_users():
    if g.current_user.role != "admin":
        return jsonify({"error": "Admin access required"}), 403

    search = (request.args.get("search") or "").strip()
    role_filter = (request.args.get("role") or "").strip().lower()
    status_filter = (request.args.get("status") or "").strip().lower()
    sort_by = (request.args.get("sort") or "name").strip().lower()
    order = (request.args.get("order") or "asc").strip().lower()

    query = User.query
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                User.name.ilike(pattern),
                User.email.ilike(pattern),
                User.username.ilike(pattern),
            )
        )
    if role_filter in ("user", "teacher", "admin"):
        query = query.filter(User.role == role_filter)
    if status_filter == "active":
        query = query.filter(User.is_active.is_(True))
    elif status_filter == "inactive":
        query = query.filter(User.is_active.is_(False))

    sort_columns = {
        "name": User.name,
        "xp": User.xp,
        "eco_coins": User.eco_coins,
        "id": User.id,
        "role": User.role,
    }
    sort_col = sort_columns.get(sort_by, User.name)
    query = query.order_by(sort_col.desc() if order == "desc" else sort_col.asc())

    return jsonify({"users": [user.to_dict() for user in query.all()]})


@app.route('/admin/users/<int:user_id>', methods=['PATCH'])
@require_authenticated_user
def update_admin_user(user_id):
    if g.current_user.role != "admin":
        return jsonify({"error": "Admin access required"}), 403
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return jsonify({"error": "Provide a user status or role to update"}), 400
    if set(data) - {"is_active", "role", "teacher_status"}:
        return jsonify({"error": "Only account status, role, and teacher_status can be updated"}), 400
    if "is_active" in data and not isinstance(data["is_active"], bool):
        return jsonify({"error": "is_active must be a boolean"}), 400
    if "role" in data and data["role"] not in {"user", "teacher", "admin"}:
        return jsonify({"error": "Role must be user, teacher, or admin"}), 400
    if "teacher_status" in data and data["teacher_status"] not in {"approved", "rejected"}:
        return jsonify({"error": "teacher_status must be approved or rejected"}), 400
    if "role" in data and not g.current_user.is_super_admin:
        return jsonify({"error": "Only the top-level admin can change account roles"}), 403
    if user.is_super_admin:
        return jsonify({"error": "The top-level admin account cannot be changed"}), 400
    if not g.current_user.is_super_admin and user.role == "admin":
        return jsonify({"error": "Only the top-level admin can manage admin accounts"}), 403
    if user.id == g.current_user.id and data.get("is_active") is False:
        return jsonify({"error": "You cannot deactivate your own admin account"}), 400
    if user.id == g.current_user.id and data.get("role", user.role) != "admin":
        return jsonify({"error": "You cannot remove your own admin access"}), 400

    becomes_active_admin = (
        data.get("role", user.role) == "admin"
        and data.get("is_active", user.is_active)
    )
    if user.role == "admin" and user.is_active and not becomes_active_admin:
        active_admin_count = User.query.filter_by(role="admin", is_active=True).count()
        if active_admin_count <= 1:
            return jsonify({"error": "At least one active admin account must remain"}), 400

    if "is_active" in data:
        user.is_active = data["is_active"]
    if "role" in data:
        user.role = data["role"]
        if data["role"] in ("teacher", "admin"):
            user.account_type = "teacher"
            user.teacher_status = "approved"
        else:
            user.account_type = "student"
            user.teacher_status = "none"
    if "teacher_status" in data:
        user.account_type = "teacher"
        user.teacher_status = data["teacher_status"]
        if data["teacher_status"] == "approved" and user.role == "user":
            user.role = "teacher"
        elif data["teacher_status"] == "rejected" and user.role == "teacher":
            user.role = "user"
    db.session.commit()
    return jsonify({"message": "User updated", "user": user.to_dict()})


@app.route("/auth/csrf", methods=["GET"])
def get_csrf_token():
    if not request_origin_is_allowed():
        return jsonify({"error": "Untrusted request origin"}), 403
    session, refresh_secret = get_refresh_session()
    if not session:
        return clear_auth_cookies(jsonify({"error": "Sign in to continue"})), 401

    csrf_token = derive_csrf_token(session.id, refresh_secret)
    updated = AuthSession.query.filter_by(
        id=session.id,
        refresh_token_hash=session.refresh_token_hash,
        csrf_token_hash=session.csrf_token_hash,
        revoked_at=None,
    ).update(
        {"csrf_token_hash": hash_token(csrf_token)},
        synchronize_session=False,
    )
    if not updated:
        db.session.rollback()
        return jsonify({"error": "Session expired; please sign in again"}), 401
    db.session.commit()
    response = jsonify({"csrfToken": csrf_token})
    response.set_cookie(
        "ecoquest_csrf",
        csrf_token,
        max_age=REFRESH_TOKEN_DAYS * 24 * 60 * 60,
        httponly=False,
        secure=app.config["COOKIE_SECURE"],
        samesite="Lax",
        path="/",
    )
    return response


@app.route("/auth/refresh", methods=["POST"])
def refresh_access_token():
    session, refresh_secret = get_refresh_session()
    if not session:
        return clear_auth_cookies(jsonify({"error": "Sign in to continue"})), 401
    if not csrf_request_is_valid(session):
        return jsonify({"error": "Invalid CSRF token or request origin"}), 403

    user = db.session.get(User, session.user_id)
    if not user or not user.is_active:
        session.revoked_at = datetime.utcnow()
        db.session.commit()
        return clear_auth_cookies(jsonify({"error": "This account is inactive"})), 401

    new_refresh_secret = secrets.token_urlsafe(48)
    new_csrf_token = derive_csrf_token(session.id, new_refresh_secret)
    updated = AuthSession.query.filter_by(
        id=session.id,
        refresh_token_hash=hash_token(refresh_secret),
        csrf_token_hash=session.csrf_token_hash,
        revoked_at=None,
    ).filter(
        AuthSession.expires_at > datetime.utcnow()
    ).update(
        {
            "refresh_token_hash": hash_token(new_refresh_secret),
            "csrf_token_hash": hash_token(new_csrf_token),
        },
        synchronize_session=False,
    )
    if not updated:
        db.session.rollback()
        return clear_auth_cookies(jsonify({"error": "Session expired; please sign in again"})), 401
    db.session.commit()

    response = jsonify({
        "accessToken": create_access_token(user),
        "csrfToken": new_csrf_token,
        "user": user.to_dict(),
    })
    return set_auth_cookies(
        response, f"{session.id}.{new_refresh_secret}", new_csrf_token
    )


@app.route("/auth/logout", methods=["POST"])
def logout():
    session, _ = get_refresh_session()
    if session:
        if not csrf_request_is_valid(session):
            return jsonify({"error": "Invalid CSRF token or request origin"}), 403
        session.revoked_at = datetime.utcnow()
        db.session.commit()
    response = jsonify({"message": "Signed out"})
    return clear_auth_cookies(response)


@app.route("/auth/recovery/setup", methods=["POST"])
@require_authenticated_user
def setup_recovery():
    data = request.get_json(silent=True) or {}
    question = data.get("recoveryQuestion")
    answer = data.get("recoveryAnswer")
    if not isinstance(question, str) or not 5 <= len(question.strip()) <= 200:
        return jsonify({"error": "Recovery question must be between 5 and 200 characters"}), 400
    if not isinstance(answer, str) or not 2 <= len(answer.strip()) <= 120:
        return jsonify({"error": "Recovery answer must be between 2 and 120 characters"}), 400

    raw_code = f"ECO-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}"
    user = g.current_user
    user.recovery_question = question.strip()
    user.set_recovery_answer(answer)
    user.set_backup_code(raw_code)
    db.session.commit()
    return jsonify({
        "message": "Recovery question and backup code saved",
        "recoveryQuestion": user.recovery_question,
        "backupCode": raw_code,
    }), 200


@app.route("/auth/recovery/question", methods=["POST"])
def get_recovery_question():
    data = request.get_json(silent=True) or {}
    email = data.get("email")
    if not isinstance(email, str) or not email.strip():
        return jsonify({"error": "Email is required"}), 400
    user = User.query.filter_by(email=email.strip().lower()).first()
    if not user or not user.recovery_question:
        return jsonify({"error": "No recovery question is configured for this email"}), 404
    return jsonify({"recoveryQuestion": user.recovery_question}), 200


@app.route("/auth/recovery/reset", methods=["POST"])
def recover_password():
    data = request.get_json(silent=True) or {}
    email = data.get("email")
    new_password = data.get("newPassword")
    recovery_answer = data.get("recoveryAnswer")
    backup_code = data.get("backupCode")

    if not isinstance(email, str) or not email.strip():
        return jsonify({"error": "Email is required"}), 400
    if not isinstance(new_password, str) or not 8 <= len(new_password) <= 128:
        return jsonify({"error": "Password must be between 8 and 128 characters"}), 400
    if not recovery_answer and not backup_code:
        return jsonify({"error": "Provide your recovery answer or backup code"}), 400

    user = User.query.filter_by(email=email.strip().lower()).first()
    if not user or not user.is_active:
        return jsonify({"error": "Invalid recovery details"}), 401

    verified_by_code = bool(backup_code and user.check_backup_code(backup_code))
    verified_by_answer = bool(recovery_answer and user.check_recovery_answer(recovery_answer))
    if not (verified_by_code or verified_by_answer):
        return jsonify({"error": "Invalid recovery answer or backup code"}), 401

    user.set_password(new_password)
    if verified_by_code:
        user.backup_code_hash = None
    AuthSession.query.filter_by(user_id=user.id, revoked_at=None).update(
        {"revoked_at": datetime.utcnow()},
        synchronize_session=False,
    )
    db.session.commit()
    return jsonify({"message": "Password reset successful. Sign in with your new password."}), 200


def mission_period_key(frequency, current_date=None):
    current_date = current_date or datetime.utcnow().date()
    if frequency == "daily":
        return current_date.isoformat()
    iso_year, iso_week, _ = current_date.isocalendar()
    return f"{iso_year}-W{iso_week:02d}"


def user_mission_stats(user):
    completions = MissionCompletion.query.filter_by(user_id=user.id).all()
    mission_points = sum(completion.points_earned for completion in completions)
    return {
        "points": max(user.xp or 0, mission_points),
        "ecoCoins": user.eco_coins or 0,
        "completedCount": len(completions),
        "streak": calculate_user_streak(user.id),
    }


@app.route("/missions", methods=["GET"])
@require_authenticated_user
def get_user_missions():
    user = g.current_user

    missions = Mission.query.filter_by(active=True).order_by(Mission.created_at.desc()).all()
    completions = MissionCompletion.query.filter_by(user_id=user.id).all()
    completion_lookup = {
        (completion.mission_id, completion.period_key): completion
        for completion in completions
    }
    mission_data = []
    for mission in missions:
        completion = completion_lookup.get(
            (mission.id, mission_period_key(mission.frequency))
        )
        mission_data.append({
            **mission.to_dict(),
            "completed": completion is not None,
            "reflection": completion.reflection if completion else ""
        })

    return jsonify({
        "missions": mission_data,
        "stats": user_mission_stats(user)
    })


@app.route("/missions/<int:mission_id>/complete", methods=["POST"])
@require_authenticated_user
def complete_mission(mission_id):
    data = request.get_json(silent=True) or {}
    user = g.current_user

    reflection = data.get("reflection")
    if not isinstance(reflection, str) or not 10 <= len(reflection.strip()) <= 500:
        return jsonify({"error": "Reflection must be between 10 and 500 characters"}), 400
    mission = Mission.query.filter_by(id=mission_id, active=True).first()
    if not mission:
        return jsonify({"error": "Mission not found"}), 404

    period_key = mission_period_key(mission.frequency)
    existing = MissionCompletion.query.filter_by(
        mission_id=mission.id,
        user_id=user.id,
        period_key=period_key
    ).first()
    if existing:
        return jsonify({"error": "You have already completed this mission for this period"}), 409

    completion = MissionCompletion(
        mission_id=mission.id,
        user_id=user.id,
        period_key=period_key,
        reflection=reflection.strip(),
        points_earned=mission.points
    )
    db.session.add(completion)
    award_xp_and_coins(
        user,
        mission.points,
        max(5, mission.points // 5),
        source_type="mission",
        source_id=mission.id,
        description=f"Completed mission: {mission.title}",
    )
    try:
        db.session.flush()
        new_badges = evaluate_and_award_badges(user)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "You have already completed this mission for this period"}), 409

    return jsonify({
        "message": "Mission completed",
        "stats": user_mission_stats(user),
        "newBadges": new_badges,
    }), 201


@app.route('/profile', methods=['GET'])
@require_authenticated_user
def profile():
    return jsonify({"user": g.current_user.to_dict()}), 200


@app.route("/chat", methods=["POST"])
def chat():
    """EcoBot via Pollinations.ai (free, no key)."""
    data = request.get_json(silent=True)
    user_message = data.get("message") if isinstance(data, dict) else None

    if not isinstance(user_message, str) or not user_message.strip():
        return jsonify({"reply": "Please provide a message."}), 400
    if len(user_message) > 2000:
        return jsonify({"reply": "Please keep your message under 2000 characters."}), 400

    prompt = (
        "You are EcoBot, an environmental expert. "
        f"Answer briefly and helpfully: {user_message.strip()}"
    )
    try:
        encoded_prompt = urllib.parse.quote(prompt)
        url = f"https://text.pollinations.ai/{encoded_prompt}"
        response = requests.get(url, timeout=20)

        if response.status_code == 200:
            return jsonify({"reply": response.text})
        return jsonify({"reply": "I'm having trouble connecting right now. Try again!"}), 502
    except requests.RequestException:
        app.logger.exception("EcoBot request failed")
        return jsonify({"reply": "Sorry, I encountered an error. Please try again."}), 502


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=app.config["DEBUG"])
