from functools import wraps

from flask import current_app, g, jsonify, request
import jwt

from models import User, db

JWT_ISSUER = "ecoquest-api"
JWT_AUDIENCE = "ecoquest-client"


def get_authenticated_user_from_header():
    """Validate Bearer JWT from Authorization header; return (User, error_response_tuple)."""
    scheme, separator, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not separator or not token:
        return None, (jsonify({"error": "Sign in to access this information"}), 401)
    try:
        token_data = jwt.decode(
            token,
            current_app.config["SECRET_KEY"],
            algorithms=["HS256"],
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
        )
    except jwt.InvalidTokenError:
        return None, (jsonify({"error": "Session expired; please sign in again"}), 401)

    user_id = token_data.get("sub") if isinstance(token_data, dict) else None
    if not isinstance(user_id, str) or not user_id.isdecimal():
        return None, (jsonify({"error": "Invalid session; please sign in again"}), 401)
    user = db.session.get(User, int(user_id))
    if not user:
        return None, (jsonify({"error": "User not found"}), 401)
    if not user.is_active:
        return None, (jsonify({"error": "This account is inactive"}), 403)
    return user, None


def require_authenticated_user(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user, error_response = get_authenticated_user_from_header()
        if error_response is not None:
            return error_response
        g.current_user = user
        return view(*args, **kwargs)

    return wrapped
