from datetime import datetime, timedelta, timezone

import mysql.connector
import jwt
from flask import Blueprint, request, jsonify, current_app
from werkzeug.security import check_password_hash

from config import DB_CONFIG


auth_bp = Blueprint("auth_bp", __name__)


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


def decode_bearer_token():
    authorization = request.headers.get("Authorization", "")
    if not authorization.startswith("Bearer "):
        return None

    token = authorization.split(" ", 1)[1].strip()
    if not token:
        return None

    try:
        return jwt.decode(
            token,
            current_app.config["JWT_SECRET_KEY"],
            algorithms=["HS256"],
        )
    except jwt.InvalidTokenError:
        return None


@auth_bp.route("/api/auth/login", methods="POST")
def login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))

    if not username or not password:
        return jsonify({"status": "error", "message": "Username and password are required."}), 400

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT user_id, full_name, username, password_hash, role, status
            FROM users
            WHERE username = %s
            LIMIT 1
        """, (username,))
        user = cursor.fetchone()

        if not user or user["status"] != "ACTIVE":
            return jsonify({"status": "error", "message": "Invalid username or password."}), 401

        if not check_password_hash(user["password_hash"], password):
            return jsonify({"status": "error", "message": "Invalid username or password."}), 401

        now = datetime.now(timezone.utc)
        payload = {
            "sub": str(user["user_id"]),
            "username": user["username"],
            "role": user["role"],
            "iat": now,
            "exp": now + timedelta(hours=8),
        }
        token = jwt.encode(payload, current_app.config["JWT_SECRET_KEY"], algorithm="HS256")

        cursor.execute("UPDATE users SET last_login = NOW() WHERE user_id = %s", (user["user_id"],))
        connection.commit()

        return jsonify({
            "status": "success",
            "token": token,
            "user": {
                "user_id": user["user_id"],
                "full_name": user["full_name"],
                "username": user["username"],
                "role": user["role"],
            },
        })
    except mysql.connector.Error:
        return jsonify({"status": "error", "message": "Authentication service is unavailable."}), 500
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


@auth_bp.route("/api/auth/me", methods=["GET"])
def me():
    claims = decode_bearer_token()
    if not claims:
        return jsonify({"status": "error", "message": "Authentication required."}), 401

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT user_id, full_name, username, role, status
            FROM users
            WHERE user_id = %s
            LIMIT 1
        """, (claims["sub"],))
        user = cursor.fetchone()
        if not user or user["status"] != "ACTIVE":
            return jsonify({"status": "error", "message": "Account is inactive or unavailable."}), 401
        return jsonify({"status": "success", "user": user})
    except mysql.connector.Error:
        return jsonify({"status": "error", "message": "Authentication service is unavailable."}), 500
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()
