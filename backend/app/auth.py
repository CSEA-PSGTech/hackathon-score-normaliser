"""JWT auth for the API — tokens in the Authorization header (cross-origin friendly)."""
import json
import time
import hmac
from functools import wraps
import jwt
from flask import request, jsonify, current_app
from werkzeug.security import check_password_hash


def load_admins():
    admins = []
    u, p = current_app.config.get("ADMIN_USERNAME"), current_app.config.get("ADMIN_PASSWORD")
    if u and p:
        admins.append({"username": u, "password": p})
    try:
        with open(current_app.config["CONFIG_FILE"], encoding="utf-8") as f:
            admins += json.load(f).get("admins", [])
    except Exception:
        pass
    return admins or [{"username": "admin", "password": "compute50"}]


def verify_credentials(username, password):
    for a in load_admins():
        if a.get("username") == username:
            stored = str(a.get("password", ""))
            if stored.startswith(("pbkdf2:", "scrypt:")):
                try:
                    return check_password_hash(stored, password)
                except Exception:
                    return False
            return hmac.compare_digest(stored, password)
    return False


def make_token(username):
    payload = {"sub": username, "iat": int(time.time()),
               "exp": int(time.time()) + current_app.config["TOKEN_TTL_HOURS"] * 3600}
    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")


def token_required(f):
    @wraps(f)
    def wrapped(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return jsonify(error="Authentication required."), 401
        try:
            jwt.decode(header[7:], current_app.config["SECRET_KEY"], algorithms=["HS256"])
        except Exception:
            return jsonify(error="Invalid or expired token."), 401
        return f(*args, **kwargs)
    return wrapped
