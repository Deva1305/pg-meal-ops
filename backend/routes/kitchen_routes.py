from flask import Blueprint, request, jsonify
import mysql.connector
from config import DB_CONFIG
from services.kitchen_service import generate_kitchen_preparation


kitchen_bp = Blueprint("kitchen_bp", __name__)


@kitchen_bp.route("/api/kitchen", methods=["GET"])
def get_kitchen_preparation():
    preparation_date = request.args.get("date")
    if not preparation_date:
        return jsonify({"status": "error", "message": "date parameter is required"}), 400
    connection = None
    cursor = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT preparation_id, preparation_date, meal_type,
                   veg_restaurant_count, veg_delivery_count,
                   non_veg_restaurant_count, non_veg_delivery_count,
                   total_veg_count, total_non_veg_count, total_meal_count,
                   preparation_status, prepared_by, notes
            FROM kitchen_preparation
            WHERE preparation_date = %s
            ORDER BY FIELD(meal_type, 'BREAKFAST', 'LUNCH', 'DINNER')
        """, (preparation_date,))
        return jsonify({"status": "success", "preparation_date": preparation_date, "preparations": cursor.fetchall()})
    except mysql.connector.Error as error:
        return jsonify({"status": "error", "message": str(error)}), 500
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@kitchen_bp.route("/api/kitchen/generate", methods=["POST"])
def generate_kitchen():

    data = request.get_json()

    if not data or not data.get("preparation_date"):
        return jsonify({
            "status": "error",
            "message": "preparation_date is required"
        }), 400

    result = generate_kitchen_preparation(
        data["preparation_date"]
    )

    if not result["success"]:
        return jsonify({
            "status": "error",
            "message": result["error"]
        }), 500

    return jsonify({
        "status": "success",
        "message": "Kitchen preparation generated successfully",
        "preparation_date": result["preparation_date"],
        "results": result["results"]
    })
