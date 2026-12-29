from flask import Blueprint, request, jsonify
import mysql.connector
from datetime import datetime

from config import DB_CONFIG


subscription_bp = Blueprint("subscription_bp", __name__)


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


def validate_meal_locations(data):
    for field in ("breakfast_location", "lunch_location", "dinner_location"):
        value = data.get(field)
        if value in (None, ""):
            continue
        normalized = str(value).upper()
        if normalized not in ("DELIVERY", "RESTAURANT"):
            return field
        data[field] = normalized
    return None


def validate_delivery_amounts(data):
    try:
        rate = float(data.get("delivery_rate_per_meal", 300) or 0)
        amount = float(data.get("delivery_amount", 0) or 0)
    except (TypeError, ValueError):
        return "Delivery amounts must be valid numbers."
    if rate < 0 or amount < 0:
        return "Delivery amounts cannot be negative."
    data["delivery_rate_per_meal"] = rate
    data["delivery_amount"] = amount
    return None


def sync_planned_meals_for_subscription(cursor, subscription_id):
    """Bring generated, not-yet-sent meals in line with the edited subscription."""
    cursor.execute("""
        SELECT s.customer_id, s.start_date, s.end_date, s.status, s.food_type,
               s.selected_breakfast, s.selected_lunch, s.selected_dinner,
               s.weekday_lunch_only, s.weekday_dinner_only,
               s.breakfast_location, s.lunch_location,
               s.dinner_location, c.meal_location, c.pg_name, c.room_number, c.address
        FROM subscriptions s
        INNER JOIN customers c ON c.customer_id = s.customer_id
        WHERE s.subscription_id = %s
    """, (subscription_id,))
    subscription = cursor.fetchone()
    if not subscription:
        return

    cursor.execute("SELECT CURDATE() AS service_date")
    service_date = cursor.fetchone()["service_date"]
    if (subscription["status"] == "ACTIVE"
            and subscription["start_date"] <= service_date <= subscription["end_date"]):
        meal_fields = {
            "BREAKFAST": ("selected_breakfast", "breakfast_location"),
            "LUNCH": ("selected_lunch", "lunch_location"),
            "DINNER": ("selected_dinner", "dinner_location"),
        }
        for meal_type, (selected_field, location_field) in meal_fields.items():
            if not subscription[selected_field]:
                continue
            if (meal_type == "LUNCH" and subscription["weekday_lunch_only"]
                    and service_date.weekday() >= 5):
                continue
            if (meal_type == "DINNER" and subscription["weekday_dinner_only"]
                    and service_date.weekday() >= 5):
                continue

            cursor.execute("""
                SELECT absence_id
                FROM absences
                WHERE customer_id = %s AND subscription_id = %s
                  AND status = 'ACTIVE'
                  AND %s BETWEEN start_date AND end_date
                  AND ((%s = 'BREAKFAST' AND breakfast_absent = 1)
                    OR (%s = 'LUNCH' AND lunch_absent = 1)
                    OR (%s = 'DINNER' AND dinner_absent = 1))
                LIMIT 1
            """, (subscription["customer_id"], subscription_id, service_date,
                  meal_type, meal_type, meal_type))
            if cursor.fetchone():
                continue

            cursor.execute("""
                SELECT daily_meal_id, subscription_id, status
                FROM daily_meals
                WHERE customer_id = %s AND meal_date = %s AND meal_type = %s
                LIMIT 1
            """, (subscription["customer_id"], service_date, meal_type))
            existing_today = cursor.fetchone()
            if existing_today and existing_today["subscription_id"] != subscription_id:
                continue
            if existing_today and existing_today["status"] == "CANCELLED":
                cursor.execute("""
                    SELECT delivery_id
                    FROM deliveries
                    WHERE daily_meal_id = %s
                      AND delivery_status IN ('OUT_FOR_DELIVERY', 'DELIVERED', 'FAILED')
                    LIMIT 1
                """, (existing_today["daily_meal_id"],))
                if cursor.fetchone():
                    continue
                cursor.execute("""
                    UPDATE daily_meals SET status = 'PLANNED'
                    WHERE daily_meal_id = %s
                """, (existing_today["daily_meal_id"],))
                cursor.execute("""
                    UPDATE deliveries SET delivery_status = 'PENDING'
                    WHERE daily_meal_id = %s AND delivery_status = 'CANCELLED'
                      AND delivered_at IS NULL
                """, (existing_today["daily_meal_id"],))
            elif not existing_today:
                cursor.execute("""
                    SELECT food_type, meal_location
                    FROM meal_change_requests
                    WHERE customer_id = %s AND subscription_id = %s
                      AND change_date = %s AND meal_type = %s AND status = 'ACTIVE'
                    LIMIT 1
                """, (subscription["customer_id"], subscription_id, service_date, meal_type))
                meal_change = cursor.fetchone()
                food_type = (meal_change["food_type"] if meal_change and meal_change["food_type"]
                             else subscription["food_type"])
                meal_location = (meal_change["meal_location"] if meal_change and meal_change["meal_location"]
                                 else subscription[location_field] or subscription["meal_location"])
                is_delivery = meal_location == "DELIVERY"
                cursor.execute("""
                    INSERT INTO daily_meals (
                        customer_id, subscription_id, meal_date, meal_type,
                        food_type, meal_location, status, delivery_address,
                        delivery_pg_name, delivery_room_number
                    ) VALUES (%s, %s, %s, %s, %s, %s, 'PLANNED', %s, %s, %s)
                """, (subscription["customer_id"], subscription_id, service_date,
                      meal_type, food_type, meal_location,
                      subscription["address"] if is_delivery else None,
                      subscription["pg_name"] if is_delivery else None,
                      subscription["room_number"] if is_delivery else None))

    # Cancel pending route entries for meals that are no longer included,
    # outside the edited subscription dates, or excluded by a weekday rule.
    cursor.execute("""
        UPDATE deliveries d
        INNER JOIN daily_meals dm ON dm.daily_meal_id = d.daily_meal_id
        SET d.delivery_status = 'CANCELLED'
        WHERE dm.subscription_id = %s
          AND dm.meal_date >= CURDATE()
          AND dm.status = 'PLANNED'
          AND d.delivery_status IN ('PENDING', 'PACKED')
          AND (
              %s <> 'ACTIVE'
              OR dm.meal_date < %s OR dm.meal_date > %s
              OR (dm.meal_type = 'BREAKFAST' AND %s = 0)
              OR (dm.meal_type = 'LUNCH' AND (%s = 0 OR (%s = 1 AND DAYOFWEEK(dm.meal_date) IN (1, 7))))
              OR (dm.meal_type = 'DINNER' AND %s = 0)
              OR (dm.meal_type = 'DINNER' AND %s = 1 AND DAYOFWEEK(dm.meal_date) IN (1, 7))
          )
    """, (subscription_id, subscription["status"], subscription["start_date"],
          subscription["end_date"], subscription["selected_breakfast"],
          subscription["selected_lunch"], subscription["weekday_lunch_only"],
          subscription["selected_dinner"], subscription["weekday_dinner_only"]))

    cursor.execute("""
        UPDATE daily_meals dm
        SET dm.status = 'CANCELLED'
        WHERE dm.subscription_id = %s
          AND dm.meal_date >= CURDATE()
          AND dm.status = 'PLANNED'
          AND (
              %s <> 'ACTIVE'
              OR dm.meal_date < %s OR dm.meal_date > %s
              OR (dm.meal_type = 'BREAKFAST' AND %s = 0)
              OR (dm.meal_type = 'LUNCH' AND (%s = 0 OR (%s = 1 AND DAYOFWEEK(dm.meal_date) IN (1, 7))))
              OR (dm.meal_type = 'DINNER' AND %s = 0)
              OR (dm.meal_type = 'DINNER' AND %s = 1 AND DAYOFWEEK(dm.meal_date) IN (1, 7))
          )
          AND NOT EXISTS (
              SELECT 1 FROM deliveries d
              WHERE d.daily_meal_id = dm.daily_meal_id
                AND d.delivery_status IN ('OUT_FOR_DELIVERY', 'DELIVERED', 'FAILED')
          )
    """, (subscription_id, subscription["status"], subscription["start_date"],
          subscription["end_date"], subscription["selected_breakfast"],
          subscription["selected_lunch"], subscription["weekday_lunch_only"],
          subscription["selected_dinner"], subscription["weekday_dinner_only"]))

    # If a meal was cancelled by an earlier subscription edit and is now
    # included again, make that still-future planned meal active again.
    cursor.execute("""
        UPDATE daily_meals dm
        SET dm.status = 'PLANNED'
        WHERE dm.subscription_id = %s
          AND dm.meal_date >= CURDATE()
          AND dm.meal_date BETWEEN %s AND %s
          AND dm.status = 'CANCELLED'
          AND %s = 'ACTIVE'
          AND ((dm.meal_type = 'BREAKFAST' AND %s = 1)
            OR (dm.meal_type = 'LUNCH' AND %s = 1 AND (%s = 0 OR DAYOFWEEK(dm.meal_date) NOT IN (1, 7)))
            OR (dm.meal_type = 'DINNER' AND %s = 1))
          AND (dm.meal_type <> 'DINNER' OR %s = 0 OR DAYOFWEEK(dm.meal_date) NOT IN (1, 7))
          AND NOT EXISTS (
              SELECT 1 FROM absences a
              WHERE a.customer_id = dm.customer_id
                AND a.subscription_id = dm.subscription_id
                AND a.status = 'ACTIVE'
                AND dm.meal_date BETWEEN a.start_date AND a.end_date
                AND ((dm.meal_type = 'BREAKFAST' AND a.breakfast_absent = 1)
                  OR (dm.meal_type = 'LUNCH' AND a.lunch_absent = 1)
                  OR (dm.meal_type = 'DINNER' AND a.dinner_absent = 1))
          )
          AND NOT EXISTS (
              SELECT 1 FROM deliveries d
              WHERE d.daily_meal_id = dm.daily_meal_id
                AND d.delivery_status IN ('OUT_FOR_DELIVERY', 'DELIVERED', 'FAILED')
          )
    """, (subscription_id, subscription["start_date"], subscription["end_date"],
          subscription["status"], subscription["selected_breakfast"],
          subscription["selected_lunch"], subscription["weekday_lunch_only"],
          subscription["selected_dinner"], subscription["weekday_dinner_only"]))

    # Keep valid planned meals current. Date-specific meal changes take
    # precedence over the subscription defaults.
    cursor.execute("""
        UPDATE daily_meals dm
        INNER JOIN customers c ON c.customer_id = dm.customer_id
        LEFT JOIN meal_change_requests mcr
          ON mcr.customer_id = dm.customer_id
         AND mcr.subscription_id = dm.subscription_id
         AND mcr.change_date = dm.meal_date
         AND mcr.meal_type = dm.meal_type
         AND mcr.status = 'ACTIVE'
        SET dm.food_type = COALESCE(mcr.food_type, %s),
            dm.meal_location = COALESCE(
                mcr.meal_location,
                COALESCE(CASE dm.meal_type
                    WHEN 'BREAKFAST' THEN %s
                    WHEN 'LUNCH' THEN %s
                    WHEN 'DINNER' THEN %s
                END, c.meal_location)
            ),
            dm.delivery_address = IF(
                COALESCE(mcr.meal_location, COALESCE(CASE dm.meal_type
                    WHEN 'BREAKFAST' THEN %s
                    WHEN 'LUNCH' THEN %s
                    WHEN 'DINNER' THEN %s
                END, c.meal_location)) = 'DELIVERY', c.address, NULL
            ),
            dm.delivery_pg_name = IF(
                COALESCE(mcr.meal_location, COALESCE(CASE dm.meal_type
                    WHEN 'BREAKFAST' THEN %s
                    WHEN 'LUNCH' THEN %s
                    WHEN 'DINNER' THEN %s
                END, c.meal_location)) = 'DELIVERY', c.pg_name, NULL
            ),
            dm.delivery_room_number = IF(
                COALESCE(mcr.meal_location, COALESCE(CASE dm.meal_type
                    WHEN 'BREAKFAST' THEN %s
                    WHEN 'LUNCH' THEN %s
                    WHEN 'DINNER' THEN %s
                END, c.meal_location)) = 'DELIVERY', c.room_number, NULL
            )
        WHERE dm.subscription_id = %s
          AND dm.meal_date >= CURDATE()
          AND dm.meal_date BETWEEN %s AND %s
          AND dm.status = 'PLANNED'
          AND %s = 'ACTIVE'
          AND ((dm.meal_type = 'BREAKFAST' AND %s = 1)
            OR (dm.meal_type = 'LUNCH' AND %s = 1 AND (%s = 0 OR DAYOFWEEK(dm.meal_date) NOT IN (1, 7)))
            OR (dm.meal_type = 'DINNER' AND %s = 1))
          AND (dm.meal_type <> 'DINNER' OR %s = 0 OR DAYOFWEEK(dm.meal_date) NOT IN (1, 7))
          AND NOT EXISTS (
              SELECT 1 FROM deliveries d
              WHERE d.daily_meal_id = dm.daily_meal_id
                AND d.delivery_status IN ('OUT_FOR_DELIVERY', 'DELIVERED', 'FAILED')
          )
    """, (subscription["food_type"], subscription["breakfast_location"],
          subscription["lunch_location"], subscription["dinner_location"],
          subscription["breakfast_location"], subscription["lunch_location"],
          subscription["dinner_location"], subscription["breakfast_location"],
          subscription["lunch_location"], subscription["dinner_location"],
          subscription["breakfast_location"], subscription["lunch_location"],
          subscription["dinner_location"], subscription_id,
          subscription["start_date"], subscription["end_date"],
          subscription["status"], subscription["selected_breakfast"],
          subscription["selected_lunch"], subscription["weekday_lunch_only"],
          subscription["selected_dinner"], subscription["weekday_dinner_only"]))

    cursor.execute("""
        UPDATE deliveries d
        INNER JOIN daily_meals dm ON dm.daily_meal_id = d.daily_meal_id
        SET d.delivery_status = 'PENDING'
        WHERE dm.subscription_id = %s
          AND dm.meal_date >= CURDATE()
          AND dm.status = 'PLANNED'
          AND dm.meal_location = 'DELIVERY'
          AND d.delivery_status = 'CANCELLED'
          AND d.delivered_at IS NULL
    """, (subscription_id,))

    # Keep the route's saved destination aligned with its planned meal.
    cursor.execute("""
        UPDATE deliveries d
        INNER JOIN daily_meals dm ON dm.daily_meal_id = d.daily_meal_id
        SET d.pg_name = dm.delivery_pg_name,
            d.room_number = dm.delivery_room_number,
            d.delivery_address = dm.delivery_address
        WHERE dm.subscription_id = %s
          AND dm.meal_date >= CURDATE()
          AND dm.status = 'PLANNED'
          AND dm.meal_location = 'DELIVERY'
          AND d.delivery_status IN ('PENDING', 'PACKED')
    """, (subscription_id,))

    cursor.execute("""
        UPDATE deliveries d
        INNER JOIN daily_meals dm ON dm.daily_meal_id = d.daily_meal_id
        SET d.delivery_status = 'CANCELLED'
        WHERE dm.subscription_id = %s
          AND dm.meal_date >= CURDATE()
          AND dm.status = 'PLANNED'
          AND dm.meal_location = 'RESTAURANT'
          AND d.delivery_status IN ('PENDING', 'PACKED')
    """, (subscription_id,))

    cursor.execute("""
        INSERT INTO deliveries (daily_meal_id, customer_id, delivery_date, meal_type,
                                pg_name, room_number, delivery_address, delivery_status)
        SELECT dm.daily_meal_id, dm.customer_id, dm.meal_date, dm.meal_type,
               dm.delivery_pg_name, dm.delivery_room_number, dm.delivery_address, 'PENDING'
        FROM daily_meals dm
        WHERE dm.subscription_id = %s
          AND dm.meal_date >= CURDATE()
          AND dm.status = 'PLANNED'
          AND dm.meal_location = 'DELIVERY'
          AND NOT EXISTS (
              SELECT 1 FROM deliveries d WHERE d.daily_meal_id = dm.daily_meal_id
          )
    """, (subscription_id,))


@subscription_bp.route("/api/subscriptions/weekly-lunch-schedule", methods=["PUT"])
def bulk_update_weekly_lunch_schedule():
    data = request.get_json(silent=True) or {}
    ids = data.get("subscription_ids")
    enabled = data.get("weekday_lunch_only")
    if not isinstance(ids, list) or not ids or len(ids) > 500:
        return jsonify({"status": "error", "message": "Select at least one subscription."}), 400
    try:
        ids = list(dict.fromkeys(int(value) for value in ids))
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "Subscription selection is invalid."}), 400
    if not isinstance(enabled, bool):
        return jsonify({"status": "error", "message": "Choose a weekly lunch schedule."}), 400

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        placeholders = ", ".join(["%s"] * len(ids))
        cursor.execute(f"""
            SELECT COUNT(*) AS matched_count
            FROM subscriptions
            WHERE selected_lunch = 1
              AND status = 'ACTIVE'
              AND subscription_id IN ({placeholders})
        """, tuple(ids))
        matched_count = cursor.fetchone()["matched_count"]
        cursor.execute(f"""
            UPDATE subscriptions
            SET weekday_lunch_only = %s
            WHERE selected_lunch = 1
              AND status = 'ACTIVE'
              AND subscription_id IN ({placeholders})
        """, (enabled, *ids))
        for subscription_id in ids:
            sync_planned_meals_for_subscription(cursor, subscription_id)
        connection.commit()
        return jsonify({
            "status": "success",
            "message": "Weekly lunch schedules updated.",
            "updated_count": matched_count
        })
    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        return jsonify({"status": "error", "message": str(error)}), 500
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# ==================================================
# GET ALL SUBSCRIPTIONS
# ==================================================

@subscription_bp.route("/api/subscriptions", methods=["GET"])
def get_subscriptions():

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                s.subscription_id,
                s.customer_id,
                c.customer_code,
                c.full_name,
                c.phone,
                c.pg_name,
                c.room_number,
                c.meal_location AS customer_meal_location,

                s.plan_id,
                mp.plan_name,
                mp.meals_per_day,

                s.start_date,
                s.end_date,

                s.food_type,

                s.selected_breakfast,
                s.selected_lunch,
                s.weekday_lunch_only,
                s.weekday_dinner_only,
                s.breakfast_location,
                s.lunch_location,
                s.dinner_location,
                s.delivery_rate_per_meal,
                s.delivery_amount,
                s.balance_due,
                s.balance_month,
                s.selected_dinner,

                s.monthly_amount,
                CASE
                    WHEN c.status <> 'ACTIVE' AND s.status = 'ACTIVE' THEN 'PAUSED'
                    WHEN s.status = 'ACTIVE' AND s.end_date < CURDATE() THEN 'EXPIRED'
                    ELSE s.status
                END AS status,
                s.notes,

                s.created_at,
                s.updated_at

            FROM subscriptions s

            INNER JOIN customers c
                ON s.customer_id = c.customer_id

            INNER JOIN meal_plans mp
                ON s.plan_id = mp.plan_id

            ORDER BY s.subscription_id DESC
        """)

        subscriptions = cursor.fetchall()

        return jsonify({
            "status": "success",
            "count": len(subscriptions),
            "subscriptions": subscriptions
        })

    except mysql.connector.Error as error:

        return jsonify({
            "status": "error",
            "message": str(error)
        }), 500

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ==================================================
# GET SUBSCRIPTION BY ID
# ==================================================

@subscription_bp.route("/api/subscriptions/<int:subscription_id>", methods=["GET"])
def get_subscription(subscription_id):

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                s.subscription_id,

                s.customer_id,
                c.customer_code,
                c.full_name,
                c.phone,
                c.email,
                c.pg_name,
                c.room_number,
                c.address,
                c.meal_location AS customer_meal_location,

                s.plan_id,
                mp.plan_name,
                mp.meals_per_day,

                s.start_date,
                s.end_date,

                s.food_type,

                s.selected_breakfast,
                s.selected_lunch,
                s.weekday_lunch_only,
                s.weekday_dinner_only,
                s.breakfast_location,
                s.lunch_location,
                s.dinner_location,
                s.delivery_rate_per_meal,
                s.delivery_amount,
                s.balance_due,
                s.balance_month,
                s.selected_dinner,

                s.monthly_amount,
                CASE
                    WHEN c.status <> 'ACTIVE' AND s.status = 'ACTIVE' THEN 'PAUSED'
                    WHEN s.status = 'ACTIVE' AND s.end_date < CURDATE() THEN 'EXPIRED'
                    ELSE s.status
                END AS status,
                s.notes,

                s.created_at,
                s.updated_at

            FROM subscriptions s

            INNER JOIN customers c
                ON s.customer_id = c.customer_id

            INNER JOIN meal_plans mp
                ON s.plan_id = mp.plan_id

            WHERE s.subscription_id = %s
        """, (subscription_id,))

        subscription = cursor.fetchone()

        if not subscription:

            return jsonify({
                "status": "error",
                "message": "Subscription not found"
            }), 404

        return jsonify({
            "status": "success",
            "subscription": subscription
        })

    except mysql.connector.Error as error:

        return jsonify({
            "status": "error",
            "message": str(error)
        }), 500

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ==================================================
# CREATE SUBSCRIPTION
# ==================================================

@subscription_bp.route("/api/subscriptions", methods=["POST"])
def create_subscription():

    connection = None
    cursor = None

    try:

        data = request.get_json()

        invalid_location = validate_meal_locations(data or {})
        if invalid_location:
            return jsonify({"status": "error", "message": f"{invalid_location} must be DELIVERY or RESTAURANT."}), 400
        invalid_delivery_amount = validate_delivery_amounts(data or {})
        if invalid_delivery_amount:
            return jsonify({"status": "error", "message": invalid_delivery_amount}), 400

        if not data:

            return jsonify({
                "status": "error",
                "message": "Request body must contain JSON data"
            }), 400


        # ------------------------------------------
        # REQUIRED FIELDS
        # ------------------------------------------

        required_fields = [
            "customer_id",
            "plan_id",
            "start_date",
            "end_date",
            "food_type"
        ]

        missing_fields = [
            field
            for field in required_fields
            if data.get(field) is None
        ]

        if missing_fields:

            return jsonify({
                "status": "error",
                "message": "Missing required fields",
                "fields": missing_fields
            }), 400


        # ------------------------------------------
        # VALIDATE FOOD TYPE
        # ------------------------------------------

        food_type = str(data["food_type"]).upper()

        if food_type not in ["VEG", "NON_VEG"]:

            return jsonify({
                "status": "error",
                "message": "food_type must be VEG or NON_VEG"
            }), 400


        # ------------------------------------------
        # VALIDATE DATES
        # ------------------------------------------

        try:

            start_date = datetime.strptime(
                str(data["start_date"]),
                "%Y-%m-%d"
            ).date()

            end_date = datetime.strptime(
                str(data["end_date"]),
                "%Y-%m-%d"
            ).date()

        except ValueError:

            return jsonify({
                "status": "error",
                "message": "Dates must be in YYYY-MM-DD format"
            }), 400


        if end_date < start_date:

            return jsonify({
                "status": "error",
                "message": "end_date cannot be before start_date"
            }), 400


        # ------------------------------------------
        # MEAL SELECTION
        # ------------------------------------------

        selected_breakfast = bool(
            data.get("selected_breakfast", False)
        )

        selected_lunch = bool(
            data.get("selected_lunch", False)
        )

        selected_dinner = bool(
            data.get("selected_dinner", False)
        )

        selected_meals = sum([
            selected_breakfast,
            selected_lunch,
            selected_dinner
        ])


        if selected_meals == 0:

            return jsonify({
                "status": "error",
                "message": "At least one meal must be selected"
            }), 400


        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)


        # ------------------------------------------
        # CHECK CUSTOMER
        # ------------------------------------------

        cursor.execute("""
            SELECT
                customer_id,
                status
            FROM customers
            WHERE customer_id = %s
        """, (data["customer_id"],))

        customer = cursor.fetchone()

        if not customer:

            return jsonify({
                "status": "error",
                "message": "Customer not found"
            }), 404


        if customer["status"] != "ACTIVE":

            return jsonify({
                "status": "error",
                "message": "Cannot create subscription for an inactive customer"
            }), 400


        # ------------------------------------------
        # CHECK MEAL PLAN
        # ------------------------------------------

        cursor.execute("""
            SELECT
                plan_id,
                plan_name,
                meals_per_day,
                veg_price,
                non_veg_price
            FROM meal_plans
            WHERE plan_id = %s
              AND status = 'ACTIVE'
        """, (data["plan_id"],))

        plan = cursor.fetchone()

        if not plan:

            return jsonify({
                "status": "error",
                "message": "Active meal plan not found"
            }), 404


        # ------------------------------------------
        # VALIDATE MEAL COUNT
        # ------------------------------------------

        if selected_meals != plan["meals_per_day"]:

            return jsonify({
                "status": "error",
                "message": (
                    f"{plan['plan_name']} requires exactly "
                    f"{plan['meals_per_day']} selected meals"
                ),
                "selected_meals": selected_meals,
                "required_meals": plan["meals_per_day"]
            }), 400


        # ------------------------------------------
        # CALCULATE MONTHLY AMOUNT
        # ------------------------------------------

        if food_type == "VEG":

            monthly_amount = plan["veg_price"]

        else:

            monthly_amount = plan["non_veg_price"]


        # ------------------------------------------
        # CHECK OVERLAPPING ACTIVE SUBSCRIPTION
        # ------------------------------------------

        cursor.execute("""
            SELECT subscription_id
            FROM subscriptions
            WHERE customer_id = %s

              AND status = 'ACTIVE'

              AND start_date <= %s
              AND end_date >= %s

            LIMIT 1
        """, (
            data["customer_id"],
            end_date,
            start_date
        ))

        existing_subscription = cursor.fetchone()

        if existing_subscription:

            return jsonify({
                "status": "error",
                "message": "Customer already has an overlapping active subscription",
                "existing_subscription_id":
                    existing_subscription["subscription_id"]
            }), 409


        # ------------------------------------------
        # INSERT SUBSCRIPTION
        # ------------------------------------------

        insert_query = """
            INSERT INTO subscriptions (

                customer_id,
                plan_id,

                start_date,
                end_date,

                food_type,

                selected_breakfast,
                selected_lunch,
                weekday_lunch_only,
                weekday_dinner_only,
                breakfast_location,
                lunch_location,
                dinner_location,
                delivery_rate_per_meal,
                delivery_amount,
                balance_month,
                selected_dinner,

                monthly_amount,

                status,
                notes

            )

            VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                CURDATE(),
                %s, %s, %s, %s
            )
        """

        values = (

            data["customer_id"],
            data["plan_id"],

            start_date,
            end_date,

            food_type,

            selected_breakfast,
            selected_lunch,
            bool(data.get("weekday_lunch_only", False)),
            bool(data.get("weekday_dinner_only", False)),
            data.get("breakfast_location") or None,
            data.get("lunch_location") or None,
            data.get("dinner_location") or None,
            data["delivery_rate_per_meal"],
            data["delivery_amount"],
            selected_dinner,

            monthly_amount,

            data.get("status", "ACTIVE"),

            data.get("notes")
        )


        cursor.execute(insert_query, values)
        new_subscription_id = cursor.lastrowid
        sync_planned_meals_for_subscription(cursor, new_subscription_id)
        connection.commit()


        return jsonify({

            "status": "success",

            "message": "Subscription created successfully",

            "subscription_id": new_subscription_id,

            "monthly_amount": float(monthly_amount),

            "food_type": food_type,

            "selected_meals": selected_meals,

            "plan_name": plan["plan_name"]

        }), 201


    except mysql.connector.IntegrityError as error:

        if connection:
            connection.rollback()

        return jsonify({
            "status": "error",
            "message": str(error)
        }), 409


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

        if connection:
            connection.close()


# ==================================================
# UPDATE SUBSCRIPTION
# ==================================================

@subscription_bp.route("/api/subscriptions/<int:subscription_id>", methods=["PUT"])
def update_subscription(subscription_id):

    connection = None
    cursor = None

    try:

        data = request.get_json()

        invalid_location = validate_meal_locations(data or {})
        if invalid_location:
            return jsonify({"status": "error", "message": f"{invalid_location} must be DELIVERY or RESTAURANT."}), 400
        invalid_delivery_amount = validate_delivery_amounts(data or {})
        if invalid_delivery_amount:
            return jsonify({"status": "error", "message": invalid_delivery_amount}), 400

        if not data:

            return jsonify({
                "status": "error",
                "message": "Request body must contain JSON data"
            }), 400


        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)


        # ------------------------------------------
        # CHECK SUBSCRIPTION
        # ------------------------------------------

        cursor.execute("""
            SELECT
                subscription_id,
                customer_id
            FROM subscriptions
            WHERE subscription_id = %s
        """, (subscription_id,))

        existing_subscription = cursor.fetchone()

        if not existing_subscription:

            return jsonify({
                "status": "error",
                "message": "Subscription not found"
            }), 404

        requested_status = str(data.get("status", "ACTIVE")).upper()
        if requested_status not in ("ACTIVE", "PAUSED", "CANCELLED", "EXPIRED"):
            return jsonify({
                "status": "error",
                "message": "Subscription status must be Active, Paused, Cancelled, or Expired."
            }), 400
        if requested_status == "ACTIVE":
            cursor.execute(
                "SELECT status FROM customers WHERE customer_id = %s",
                (existing_subscription["customer_id"],)
            )
            customer = cursor.fetchone()
            if not customer or customer["status"] != "ACTIVE":
                return jsonify({
                    "status": "error",
                    "message": "Activate the customer before activating their subscription."
                }), 409


        # ------------------------------------------
        # REQUIRED UPDATE FIELDS
        # ------------------------------------------

        required_fields = [
            "plan_id",
            "start_date",
            "end_date",
            "food_type"
        ]

        missing_fields = [
            field
            for field in required_fields
            if data.get(field) is None
        ]

        if missing_fields:

            return jsonify({
                "status": "error",
                "message": "Missing required fields",
                "fields": missing_fields
            }), 400


        # ------------------------------------------
        # VALIDATE FOOD TYPE
        # ------------------------------------------

        food_type = str(data["food_type"]).upper()

        if food_type not in ["VEG", "NON_VEG"]:

            return jsonify({
                "status": "error",
                "message": "food_type must be VEG or NON_VEG"
            }), 400


        # ------------------------------------------
        # VALIDATE DATES
        # ------------------------------------------

        try:

            start_date = datetime.strptime(
                str(data["start_date"]),
                "%Y-%m-%d"
            ).date()

            end_date = datetime.strptime(
                str(data["end_date"]),
                "%Y-%m-%d"
            ).date()

        except ValueError:

            return jsonify({
                "status": "error",
                "message": "Dates must be in YYYY-MM-DD format"
            }), 400


        if end_date < start_date:

            return jsonify({
                "status": "error",
                "message": "end_date cannot be before start_date"
            }), 400


        # ------------------------------------------
        # MEAL SELECTION
        # ------------------------------------------

        selected_breakfast = bool(
            data.get("selected_breakfast", False)
        )

        selected_lunch = bool(
            data.get("selected_lunch", False)
        )

        selected_dinner = bool(
            data.get("selected_dinner", False)
        )

        selected_meals = sum([
            selected_breakfast,
            selected_lunch,
            selected_dinner
        ])


        if selected_meals == 0:

            return jsonify({
                "status": "error",
                "message": "At least one meal must be selected"
            }), 400


        # ------------------------------------------
        # CHECK MEAL PLAN
        # ------------------------------------------

        cursor.execute("""
            SELECT
                plan_id,
                plan_name,
                meals_per_day,
                veg_price,
                non_veg_price
            FROM meal_plans
            WHERE plan_id = %s
              AND status = 'ACTIVE'
        """, (data["plan_id"],))

        plan = cursor.fetchone()

        if not plan:

            return jsonify({
                "status": "error",
                "message": "Active meal plan not found"
            }), 404


        # ------------------------------------------
        # VALIDATE MEAL COUNT
        # ------------------------------------------

        if selected_meals != plan["meals_per_day"]:

            return jsonify({
                "status": "error",
                "message": (
                    f"{plan['plan_name']} requires exactly "
                    f"{plan['meals_per_day']} selected meals"
                ),
                "selected_meals": selected_meals,
                "required_meals": plan["meals_per_day"]
            }), 400


        # ------------------------------------------
        # CALCULATE MONTHLY AMOUNT
        # ------------------------------------------

        if food_type == "VEG":

            monthly_amount = plan["veg_price"]

        else:

            monthly_amount = plan["non_veg_price"]


        # ------------------------------------------
        # CHECK OVERLAPPING SUBSCRIPTION
        # ------------------------------------------

        cursor.execute("""
            SELECT subscription_id
            FROM subscriptions

            WHERE customer_id = %s

              AND subscription_id != %s

              AND status = 'ACTIVE'

              AND start_date <= %s
              AND end_date >= %s

            LIMIT 1
        """, (
            existing_subscription["customer_id"],
            subscription_id,
            end_date,
            start_date
        ))

        overlapping = cursor.fetchone()

        if overlapping:

            return jsonify({
                "status": "error",
                "message": "Another active subscription overlaps these dates",
                "existing_subscription_id":
                    overlapping["subscription_id"]
            }), 409


        # ------------------------------------------
        # UPDATE
        # ------------------------------------------

        update_query = """
            UPDATE subscriptions

            SET

                plan_id = %s,

                start_date = %s,
                end_date = %s,

                food_type = %s,

                selected_breakfast = %s,
                selected_lunch = %s,
                weekday_lunch_only = %s,
                weekday_dinner_only = %s,
                breakfast_location = %s,
                lunch_location = %s,
                dinner_location = %s,
                delivery_rate_per_meal = %s,
                delivery_amount = %s,
                selected_dinner = %s,

                monthly_amount = %s,

                status = %s,

                notes = %s

            WHERE subscription_id = %s
        """

        values = (

            data["plan_id"],

            start_date,
            end_date,

            food_type,

            selected_breakfast,
            selected_lunch,
            bool(data.get("weekday_lunch_only", False)),
            bool(data.get("weekday_dinner_only", False)),
            data.get("breakfast_location") or None,
            data.get("lunch_location") or None,
            data.get("dinner_location") or None,
            data["delivery_rate_per_meal"],
            data["delivery_amount"],
            selected_dinner,

            monthly_amount,

            data.get("status", "ACTIVE"),

            data.get("notes"),

            subscription_id
        )


        cursor.execute(update_query, values)

        # Subscription edits must flow through to generated meals and any
        # pending delivery route rows in the same transaction.
        sync_planned_meals_for_subscription(cursor, subscription_id)

        connection.commit()


        return jsonify({

            "status": "success",

            "message": "Subscription updated successfully",

            "subscription_id": subscription_id,

            "monthly_amount": float(monthly_amount),

            "food_type": food_type,

            "selected_meals": selected_meals,

            "plan_name": plan["plan_name"]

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

        if connection:
            connection.close()
