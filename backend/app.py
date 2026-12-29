import os

from flask import Flask, jsonify, request
from flask_cors import CORS
import mysql.connector
import jwt

from config import DB_CONFIG, JWT_SECRET_KEY


# --------------------------------------------------
# API ROUTES
# --------------------------------------------------

from routes.customer_routes import customer_bp
from routes.subscription_routes import subscription_bp
from routes.daily_meal_routes import daily_meal_bp
from routes.kitchen_routes import kitchen_bp
from routes.meal_list_routes import meal_list_bp
from routes.delivery_routes import delivery_bp
from routes.delivery_status_routes import delivery_status_bp
from routes.payment_routes import payment_bp
from routes.customer_dashboard_routes import customer_dashboard_bp
from routes.workspace_routes import workspace_bp
from routes.auth_routes import auth_bp


# --------------------------------------------------
# FLASK APPLICATION
# --------------------------------------------------

app = Flask(__name__)


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

allowed_origins = [origin.strip() for origin in os.getenv(
    "FRONTEND_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"
).split(",") if origin.strip()]
CORS(app, resources={r"/api/*": {"origins": allowed_origins}})


# --------------------------------------------------
# JWT CONFIGURATION
# --------------------------------------------------

app.config["JWT_SECRET_KEY"] = JWT_SECRET_KEY


# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


# --------------------------------------------------
# REGISTER API ROUTES
# --------------------------------------------------

app.register_blueprint(customer_bp)

app.register_blueprint(subscription_bp)

app.register_blueprint(daily_meal_bp)

app.register_blueprint(kitchen_bp)

app.register_blueprint(meal_list_bp)

app.register_blueprint(delivery_bp)

app.register_blueprint(delivery_status_bp)

app.register_blueprint(payment_bp)

app.register_blueprint(customer_dashboard_bp)

app.register_blueprint(workspace_bp)

app.register_blueprint(auth_bp)


# --------------------------------------------------
# HOME / API STATUS
# --------------------------------------------------

@app.route("/", methods=["GET"])
def home():

    return jsonify({
        "message": "Velicham PG Management System API is running!",
        "status": "success"
    })


# --------------------------------------------------
# DATABASE HEALTH CHECK
# --------------------------------------------------

@app.route("/api/health", methods=["GET"])
def health():

    connection = None

    try:

        connection = get_db_connection()

        if connection.is_connected():

            return jsonify({
                "status": "success",
                "database": "connected",
                "message": "Flask connected to MySQL successfully!"
            })

        return jsonify({
            "status": "error",
            "database": "disconnected",
            "message": "MySQL connection failed"
        }), 500

    except mysql.connector.Error as error:

        return jsonify({
            "status": "error",
            "database": "disconnected",
            "message": str(error)
        }), 500

    finally:

        if connection and connection.is_connected():
            connection.close()


# --------------------------------------------------
# 404 ERROR HANDLER
# --------------------------------------------------

@app.errorhandler(404)
def not_found(error):

    return jsonify({
        "status": "error",
        "message": "API endpoint not found"
    }), 404


# --------------------------------------------------
# 500 ERROR HANDLER
# --------------------------------------------------

@app.errorhandler(500)
def internal_server_error(error):

    return jsonify({
        "status": "error",
        "message": "Internal server error"
    }), 500


# --------------------------------------------------
# JWT PROTECTION FOR API ROUTES
# --------------------------------------------------

@app.before_request
def require_api_authentication():
    if not request.path.startswith("/api/"):
        return None

    if request.path in ("/api/auth/login", "/api/health"):
        return None

    authorization = request.headers.get("Authorization", "")
    if not authorization.startswith("Bearer "):
        return jsonify({"status": "error", "message": "Authentication required."}), 401

    token = authorization.split(" ", 1)[1].strip()
    try:
        payload = jwt.decode(token, app.config["JWT_SECRET_KEY"], algorithms=["HS256"])
        if not payload.get("sub"):
            raise jwt.InvalidTokenError("Missing subject")
    except jwt.InvalidTokenError:
        return jsonify({"status": "error", "message": "Invalid or expired session."}), 401

    return None


# --------------------------------------------------
# START FLASK SERVER
# --------------------------------------------------

if __name__ == "__main__":

    app.run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "5001")),
        debug=os.getenv("FLASK_DEBUG", "false").lower() == "true"
    )
