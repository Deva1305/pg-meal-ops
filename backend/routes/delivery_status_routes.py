from flask import Blueprint, request, jsonify
import mysql.connector
from datetime import date

from config import DB_CONFIG


delivery_status_bp = Blueprint(
    "delivery_status_bp",
    __name__
)


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


@delivery_status_bp.route("/api/deliveries/status/bulk", methods=["PUT"])
def mark_deliveries_delivered():
    data = request.get_json(silent=True) or {}
    try:
        delivery_date = date.fromisoformat(str(data.get("delivery_date", "")))
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "Delivery date must use YYYY-MM-DD format"}), 400
    if data.get("delivery_status") != "DELIVERED":
        return jsonify({"status": "error", "message": "Bulk updates can only mark deliveries as delivered"}), 400
    meal_type = str(data.get("meal_type", "")).upper()
    if meal_type not in ("BREAKFAST", "LUNCH", "DINNER"):
        return jsonify({"status": "error", "message": "Choose Breakfast, Lunch or Dinner"}), 400

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute("""
            UPDATE deliveries
            SET delivery_status = 'DELIVERED', delivered_at = NOW()
            WHERE delivery_date = %s
              AND meal_type = %s
              AND delivery_status IN ('PENDING', 'PACKED', 'OUT_FOR_DELIVERY')
              AND (daily_meal_id IS NULL OR NOT EXISTS (
                  SELECT 1
                  FROM daily_meals dm
                  INNER JOIN absences a ON a.customer_id = dm.customer_id
                      AND a.subscription_id = dm.subscription_id
                      AND dm.meal_date BETWEEN a.start_date AND a.end_date
                      AND a.status = 'ACTIVE'
                  WHERE dm.daily_meal_id = deliveries.daily_meal_id
                    AND ((dm.meal_type = 'BREAKFAST' AND a.breakfast_absent = 1)
                      OR (dm.meal_type = 'LUNCH' AND a.lunch_absent = 1)
                      OR (dm.meal_type = 'DINNER' AND a.dinner_absent = 1))
              ))
        """, (delivery_date, meal_type))
        updated_count = cursor.rowcount
        connection.commit()
        return jsonify({
            "status": "success",
            "message": f"Active {meal_type.lower()} deliveries marked delivered",
            "updated_count": updated_count,
        })
    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        return jsonify({"status": "error", "message": str(error)}), 500
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@delivery_status_bp.route(
    "/api/deliveries/<int:delivery_id>/status",
    methods=["PUT"]
)
def update_delivery_status(delivery_id):

    data = request.get_json()

    if not data:
        return jsonify({
            "status": "error",
            "message": "Request body is required"
        }), 400

    new_status = data.get("delivery_status")
    delivery_person = data.get("delivery_person")
    notes = data.get("notes")

    allowed_statuses = [
        "PENDING",
        "PACKED",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
        "FAILED",
        "CANCELLED"
    ]

    if new_status not in allowed_statuses:
        return jsonify({
            "status": "error",
            "message": "Invalid delivery status"
        }), 400

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # --------------------------------------------------
        # CHECK DELIVERY
        # --------------------------------------------------

        cursor.execute("""
            SELECT
                delivery_id,
                delivery_status
            FROM deliveries
            WHERE delivery_id = %s
        """, (delivery_id,))

        delivery = cursor.fetchone()

        if not delivery:

            return jsonify({
                "status": "error",
                "message": "Delivery not found"
            }), 404

        # --------------------------------------------------
        # UPDATE DELIVERY
        # --------------------------------------------------

        if new_status == "DELIVERED":

            cursor.execute("""
                UPDATE deliveries
                SET
                    delivery_status = %s,
                    delivery_person = %s,
                    delivered_at = NOW(),
                    notes = %s
                WHERE delivery_id = %s
            """, (
                new_status,
                delivery_person,
                notes,
                delivery_id
            ))

        else:

            cursor.execute("""
                UPDATE deliveries
                SET
                    delivery_status = %s,
                    delivery_person = %s,
                    notes = %s
                WHERE delivery_id = %s
            """, (
                new_status,
                delivery_person,
                notes,
                delivery_id
            ))

        connection.commit()

        # --------------------------------------------------
        # GET UPDATED DELIVERY
        # --------------------------------------------------

        cursor.execute("""
            SELECT
                d.delivery_id,
                d.daily_meal_id,
                d.customer_id,
                c.customer_code,
                COALESCE(c.full_name, sm.full_name) AS full_name,
                COALESCE(c.phone, sm.phone) AS phone,
                COALESCE(dm.food_type, sm.food_type) AS food_type,
                d.delivery_date,
                d.meal_type,
                d.pg_name,
                d.room_number,
                d.delivery_address,
                d.delivery_status,
                d.delivery_person,
                d.delivered_at,
                d.notes
            FROM deliveries d
            LEFT JOIN customers c
                ON d.customer_id = c.customer_id
            LEFT JOIN daily_meals dm
                ON d.daily_meal_id = dm.daily_meal_id
            LEFT JOIN sample_meals sm
                ON d.sample_meal_id = sm.sample_meal_id
            WHERE d.delivery_id = %s
        """, (delivery_id,))

        updated_delivery = cursor.fetchone()

        return jsonify({
            "status": "success",
            "message": "Delivery status updated successfully",
            "delivery": updated_delivery
        })

    except mysql.connector.Error as error:

        if connection:
            connection.rollback()

        return jsonify({
            "status": "error",
            "message": str(error)
        }), 500

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()
