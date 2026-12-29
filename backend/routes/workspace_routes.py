from datetime import date, timedelta

import mysql.connector
from flask import Blueprint, jsonify, request

from config import DB_CONFIG


workspace_bp = Blueprint("workspace_bp", __name__)


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


@workspace_bp.route("/api/meal-plans", methods=["GET"])
def get_meal_plans():
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT plan_id, plan_name, meals_per_day, veg_price, non_veg_price,
                   includes_breakfast, includes_lunch, includes_dinner, status
            FROM meal_plans ORDER BY meals_per_day, plan_name
        """)
        return jsonify({"status": "success", "meal_plans": cursor.fetchall()})
    except mysql.connector.Error as error:
        return jsonify({"status": "error", "message": str(error)}), 500
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@workspace_bp.route("/api/absences", methods=["GET"])
def get_absences():
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT a.absence_id, a.customer_id, a.subscription_id, c.customer_code,
                   c.full_name, c.phone, c.pg_name, c.room_number,
                   a.start_date, a.end_date, a.breakfast_absent, a.lunch_absent,
                   a.dinner_absent, a.reason, a.status, a.created_at
            FROM absences a
            INNER JOIN customers c ON c.customer_id = a.customer_id
            ORDER BY a.start_date DESC, a.absence_id DESC
        """)
        return jsonify({"status": "success", "absences": cursor.fetchall()})
    except mysql.connector.Error as error:
        return jsonify({"status": "error", "message": str(error)}), 500
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@workspace_bp.route("/api/absences", methods=["POST"])
def create_absence():
    data = request.get_json(silent=True) or {}
    required = ("customer_id", "subscription_id", "start_date", "end_date")
    missing = [field for field in required if not data.get(field)]
    if missing:
        return jsonify({"status": "error", "message": "Customer, subscription and date range are required", "fields": missing}), 400
    try:
        start = date.fromisoformat(str(data["start_date"]))
        end = date.fromisoformat(str(data["end_date"]))
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "Dates must use YYYY-MM-DD format"}), 400
    if end < start:
        return jsonify({"status": "error", "message": "End date must be on or after start date"}), 400
    meals = {"breakfast_absent": bool(data.get("breakfast_absent")), "lunch_absent": bool(data.get("lunch_absent")), "dinner_absent": bool(data.get("dinner_absent"))}
    if not any(meals.values()):
        return jsonify({"status": "error", "message": "Select at least one meal"}), 400

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT subscription_id FROM subscriptions WHERE subscription_id = %s AND customer_id = %s", (data["subscription_id"], data["customer_id"]))
        if not cursor.fetchone():
            return jsonify({"status": "error", "message": "Subscription does not belong to this resident"}), 400
        cursor.execute("""
            INSERT INTO absences (customer_id, subscription_id, start_date, end_date,
                                  breakfast_absent, lunch_absent, dinner_absent, reason, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'ACTIVE')
        """, (data["customer_id"], data["subscription_id"], start, end,
              meals["breakfast_absent"], meals["lunch_absent"], meals["dinner_absent"], data.get("reason") or None))
        absence_id = cursor.lastrowid

        meal_types = [meal for meal, absent in (
            ("BREAKFAST", meals["breakfast_absent"]),
            ("LUNCH", meals["lunch_absent"]),
            ("DINNER", meals["dinner_absent"]),
        ) if absent]
        meal_placeholders = ", ".join(["%s"] * len(meal_types))
        cursor.execute(f"""
            UPDATE daily_meals
            SET status = 'CANCELLED'
            WHERE customer_id = %s AND subscription_id = %s
              AND meal_date BETWEEN %s AND %s
              AND meal_type IN ({meal_placeholders}) AND status = 'PLANNED'
        """, (data["customer_id"], data["subscription_id"], start, end, *meal_types))
        cancelled_meal_count = cursor.rowcount

        cursor.execute(f"""
            UPDATE deliveries d
            INNER JOIN daily_meals dm ON dm.daily_meal_id = d.daily_meal_id
            SET d.delivery_status = 'CANCELLED'
            WHERE dm.customer_id = %s AND dm.subscription_id = %s
              AND d.delivery_date BETWEEN %s AND %s
              AND d.meal_type IN ({meal_placeholders})
              AND dm.status = 'CANCELLED'
              AND d.delivery_status <> 'CANCELLED'
        """, (data["customer_id"], data["subscription_id"], start, end, *meal_types))
        cancelled_delivery_count = cursor.rowcount
        connection.commit()
        cursor.execute("""
            SELECT a.absence_id, a.customer_id, a.subscription_id, c.customer_code,
                   c.full_name, c.phone, c.pg_name, c.room_number, a.start_date, a.end_date,
                   a.breakfast_absent, a.lunch_absent, a.dinner_absent, a.reason, a.status, a.created_at
            FROM absences a INNER JOIN customers c ON c.customer_id = a.customer_id
            WHERE a.absence_id = %s
        """, (absence_id,))
        return jsonify({
            "status": "success", "absence": cursor.fetchone(),
            "cancelled_meal_count": cancelled_meal_count,
            "cancelled_delivery_count": cancelled_delivery_count,
        }), 201
    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        return jsonify({"status": "error", "message": str(error)}), 500
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@workspace_bp.route("/api/absences/<int:absence_id>", methods=["PUT"])
def update_absence(absence_id):
    data = request.get_json(silent=True) or {}
    status = data.get("status")
    if status not in ("ACTIVE", "CANCELLED"):
        return jsonify({"status": "error", "message": "Status must be ACTIVE or CANCELLED"}), 400
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute("UPDATE absences SET status = %s WHERE absence_id = %s", (status, absence_id))
        if cursor.rowcount == 0:
            cursor.execute("SELECT absence_id FROM absences WHERE absence_id = %s", (absence_id,))
            if not cursor.fetchone():
                return jsonify({"status": "error", "message": "Absence record not found"}), 404
        connection.commit()
        return jsonify({"status": "success", "message": "Absence status updated"})
    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        return jsonify({"status": "error", "message": str(error)}), 500
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@workspace_bp.route("/api/menu", methods=["GET"])
def get_menu():
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT menu_id, day_of_week, meal_type, menu_name, food_type, is_active FROM menu ORDER BY FIELD(day_of_week, 'MONDAY','TUESDAY','WEDNESDAY','THURSDAY','FRIDAY','SATURDAY','SUNDAY'), FIELD(meal_type, 'BREAKFAST','LUNCH','DINNER'), menu_name")
        return jsonify({"status": "success", "menu": cursor.fetchall()})
    except mysql.connector.Error as error:
        return jsonify({"status": "error", "message": str(error)}), 500
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@workspace_bp.route("/api/menu", methods=["POST"])
def create_menu_item():
    data = request.get_json(silent=True) or {}
    days = ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY")
    meals = ("BREAKFAST", "LUNCH", "DINNER")
    food_types = ("VEG", "NON_VEG", "BOTH")
    day = str(data.get("day_of_week", "")).upper()
    meal = str(data.get("meal_type", "")).upper()
    food = str(data.get("food_type", "BOTH")).upper()
    name = str(data.get("menu_name", "")).strip()
    if day not in days or meal not in meals or food not in food_types or not name:
        return jsonify({"status": "error", "message": "Provide a menu name, valid day, meal and food type"}), 400
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("INSERT INTO menu (day_of_week, meal_type, menu_name, food_type, is_active) VALUES (%s, %s, %s, %s, 1)", (day, meal, name, food))
        menu_id = cursor.lastrowid
        connection.commit()
        cursor.execute("SELECT menu_id, day_of_week, meal_type, menu_name, food_type, is_active FROM menu WHERE menu_id = %s", (menu_id,))
        return jsonify({"status": "success", "menu_item": cursor.fetchone()}), 201
    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        return jsonify({"status": "error", "message": str(error)}), 500
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@workspace_bp.route("/api/samples", methods=["GET"])
def get_sample_food():
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT sm.sample_meal_id, sm.full_name, sm.phone, sm.sample_date, sm.meal_location,
                   sm.meal_type, sm.food_type, sm.pg_name, sm.room_number,
                   sm.delivery_address, sm.status, d.delivery_id, d.delivery_status
            FROM sample_meals sm
            LEFT JOIN deliveries d ON d.sample_meal_id = sm.sample_meal_id
            ORDER BY sm.sample_date DESC, FIELD(sm.meal_type, 'BREAKFAST','LUNCH','DINNER'), sm.full_name
        """)
        return jsonify({"status": "success", "samples": cursor.fetchall()})
    except mysql.connector.Error as error:
        return jsonify({"status": "error", "message": str(error)}), 500
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@workspace_bp.route("/api/samples", methods=["POST"])
def create_sample_food():
    data = request.get_json(silent=True) or {}
    name = str(data.get("full_name", "")).strip()
    food_type = str(data.get("food_type", "VEG")).upper()
    meal_location = str(data.get("meal_location", "DELIVERY")).upper()
    meal_types = [str(meal).upper() for meal in (data.get("meals") or [])]
    if not name or not data.get("start_date") or not data.get("end_date") or not str(data.get("pg_name", "")).strip():
        return jsonify({"status": "error", "message": "Name, location, and date range are required"}), 400
    if not meal_types or any(meal not in ("BREAKFAST", "LUNCH", "DINNER") for meal in meal_types):
        return jsonify({"status": "error", "message": "Select at least one valid meal"}), 400
    if food_type not in ("VEG", "NON_VEG"):
        return jsonify({"status": "error", "message": "Food type must be VEG or NON_VEG"}), 400
    if meal_location not in ("DELIVERY", "RESTAURANT"):
        return jsonify({"status": "error", "message": "Meal location must be DELIVERY or RESTAURANT"}), 400
    try:
        start = date.fromisoformat(str(data["start_date"]))
        end = date.fromisoformat(str(data["end_date"]))
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "Dates must use YYYY-MM-DD format"}), 400
    if end < start:
        return jsonify({"status": "error", "message": "End date must be on or after start date"}), 400

    connection = None
    cursor = None
    created = 0
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        current = start
        while current <= end:
            for meal in meal_types:
                cursor.execute("""
                    INSERT INTO sample_meals
                        (full_name, phone, sample_date, meal_type, food_type, meal_location,
                         pg_name, room_number, delivery_address, status, notes)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'CONFIRMED', %s)
                """, (name, str(data.get("phone", "")).strip(), current, meal, food_type,
                      meal_location,
                      str(data["pg_name"]).strip(), str(data.get("room_number", "")).strip() or None,
                      str(data.get("delivery_address", "")).strip() or None,
                      str(data.get("notes", "")).strip() or None))
                sample_id = cursor.lastrowid
                if meal_location == "DELIVERY":
                    cursor.execute("""
                        INSERT INTO deliveries
                            (sample_meal_id, delivery_date, meal_type, pg_name, room_number,
                             delivery_address, delivery_status, notes)
                        VALUES (%s, %s, %s, %s, %s, %s, 'PENDING', %s)
                    """, (sample_id, current, meal, str(data["pg_name"]).strip(),
                          str(data.get("room_number", "")).strip() or None,
                          str(data.get("delivery_address", "")).strip() or None,
                          str(data.get("notes", "")).strip() or None))
                    created += 1
            current += timedelta(days=1)
        connection.commit()
        return jsonify({"status": "success", "created_count": created,
                        "message": (f"{created} sample delivery record(s) added to the route" if meal_location == "DELIVERY"
                                    else "Sample meal saved as restaurant service; no delivery added")}), 201
    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        return jsonify({"status": "error", "message": str(error)}), 500
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@workspace_bp.route("/api/menu/<int:menu_id>", methods=["PUT"])
def update_menu_item(menu_id):
    data = request.get_json(silent=True) or {}
    if "is_active" in data:
        connection = None
        cursor = None
        try:
            connection = get_db_connection()
            cursor = connection.cursor()
            cursor.execute("UPDATE menu SET is_active = %s WHERE menu_id = %s", (bool(data["is_active"]), menu_id))
            if cursor.rowcount == 0:
                cursor.execute("SELECT menu_id FROM menu WHERE menu_id = %s", (menu_id,))
                if not cursor.fetchone():
                    return jsonify({"status": "error", "message": "Menu item not found"}), 404
            connection.commit()
            return jsonify({"status": "success", "message": "Menu item updated"})
        except mysql.connector.Error as error:
            if connection:
                connection.rollback()
            return jsonify({"status": "error", "message": str(error)}), 500
        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()
    return jsonify({"status": "error", "message": "is_active is required"}), 400
