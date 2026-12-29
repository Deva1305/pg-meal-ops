import mysql.connector
from config import DB_CONFIG


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


def generate_deliveries(delivery_date):
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # --------------------------------------------------
        # FIND DELIVERY MEALS
        # --------------------------------------------------

        cursor.execute("""
            SELECT
                dm.daily_meal_id,
                dm.customer_id,
                dm.meal_date,
                dm.meal_type,
                COALESCE(mcr.food_type, s.food_type, dm.food_type) AS food_type,
                c.pg_name AS delivery_pg_name,
                c.room_number AS delivery_room_number,
                c.address AS delivery_address,
                dm.status,
                c.full_name,
                c.phone
            FROM daily_meals dm
            INNER JOIN customers c
                ON dm.customer_id = c.customer_id
            INNER JOIN subscriptions s
                ON dm.subscription_id = s.subscription_id
            LEFT JOIN meal_change_requests mcr
                ON mcr.customer_id = dm.customer_id
               AND mcr.subscription_id = dm.subscription_id
               AND mcr.change_date = dm.meal_date
               AND mcr.meal_type = dm.meal_type
               AND mcr.status = 'ACTIVE'
            WHERE dm.meal_date = %s
              AND c.status = 'ACTIVE'
              AND s.status = 'ACTIVE'
              AND dm.meal_date BETWEEN s.start_date AND s.end_date
              AND ((dm.meal_type = 'BREAKFAST' AND s.selected_breakfast = 1)
                OR (dm.meal_type = 'LUNCH' AND s.selected_lunch = 1
                    AND (s.weekday_lunch_only = 0 OR DAYOFWEEK(dm.meal_date) NOT IN (1, 7)))
                OR (dm.meal_type = 'DINNER' AND s.selected_dinner = 1))
              AND (dm.meal_type <> 'DINNER' OR s.weekday_dinner_only = 0
                   OR DAYOFWEEK(dm.meal_date) NOT IN (1, 7))
              AND COALESCE(mcr.meal_location, COALESCE(CASE dm.meal_type
                    WHEN 'BREAKFAST' THEN s.breakfast_location
                    WHEN 'LUNCH' THEN s.lunch_location
                    WHEN 'DINNER' THEN s.dinner_location
                  END, c.meal_location)) = 'DELIVERY'
              AND dm.status = 'PLANNED'
              AND NOT EXISTS (
                  SELECT 1
                  FROM absences a
                  WHERE a.customer_id = dm.customer_id
                    AND a.subscription_id = dm.subscription_id
                    AND a.status = 'ACTIVE'
                    AND dm.meal_date BETWEEN a.start_date AND a.end_date
                    AND ((dm.meal_type = 'BREAKFAST' AND a.breakfast_absent = 1)
                      OR (dm.meal_type = 'LUNCH' AND a.lunch_absent = 1)
                      OR (dm.meal_type = 'DINNER' AND a.dinner_absent = 1))
              )
            ORDER BY
                FIELD(dm.meal_type, 'BREAKFAST', 'LUNCH', 'DINNER'),
                dm.delivery_pg_name,
                dm.delivery_room_number,
                c.full_name
        """, (delivery_date,))

        meals = cursor.fetchall()

        generated = []
        skipped = []

        # --------------------------------------------------
        # CREATE DELIVERY RECORDS
        # --------------------------------------------------

        for meal in meals:

            # Check whether delivery already exists
            cursor.execute("""
                SELECT delivery_id
                FROM deliveries
                WHERE daily_meal_id = %s
            """, (meal["daily_meal_id"],))

            existing = cursor.fetchone()

            if existing:

                skipped.append({
                    "daily_meal_id": meal["daily_meal_id"],
                    "delivery_id": existing["delivery_id"],
                    "reason": "Delivery already exists"
                })

                continue

            # Create delivery
            cursor.execute("""
                INSERT INTO deliveries (
                    daily_meal_id,
                    customer_id,
                    delivery_date,
                    meal_type,
                    pg_name,
                    room_number,
                    delivery_address,
                    delivery_status,
                    notes
                )
                VALUES (
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    'PENDING',
                    NULL
                )
            """, (
                meal["daily_meal_id"],
                meal["customer_id"],
                meal["meal_date"],
                meal["meal_type"],
                meal["delivery_pg_name"],
                meal["delivery_room_number"],
                meal["delivery_address"]
            ))

            delivery_id = cursor.lastrowid

            generated.append({
                "delivery_id": delivery_id,
                "daily_meal_id": meal["daily_meal_id"],
                "customer_id": meal["customer_id"],
                "full_name": meal["full_name"],
                "phone": meal["phone"],
                "meal_type": meal["meal_type"],
                "food_type": meal["food_type"],
                "pg_name": meal["delivery_pg_name"],
                "room_number": meal["delivery_room_number"],
                "delivery_address": meal["delivery_address"],
                "delivery_status": "PENDING"
            })

        # Sample requests are stored separately from resident meal plans, but
        # still belong on the same delivery route. Keep generation idempotent.
        cursor.execute("""
            SELECT sample_meal_id, full_name, phone, sample_date, meal_type,
                   food_type, pg_name, room_number, delivery_address
            FROM sample_meals
            WHERE sample_date = %s AND meal_location = 'DELIVERY'
              AND status <> 'CANCELLED'
            ORDER BY FIELD(meal_type, 'BREAKFAST', 'LUNCH', 'DINNER'), pg_name, room_number, full_name
        """, (delivery_date,))
        samples = cursor.fetchall()
        for sample in samples:
            cursor.execute("SELECT delivery_id FROM deliveries WHERE sample_meal_id = %s", (sample["sample_meal_id"],))
            existing = cursor.fetchone()
            if existing:
                skipped.append({"sample_meal_id": sample["sample_meal_id"], "delivery_id": existing["delivery_id"], "reason": "Delivery already exists"})
                continue
            cursor.execute("""
                INSERT INTO deliveries (sample_meal_id, delivery_date, meal_type, pg_name,
                    room_number, delivery_address, delivery_status)
                VALUES (%s, %s, %s, %s, %s, %s, 'PENDING')
            """, (sample["sample_meal_id"], sample["sample_date"], sample["meal_type"],
                  sample["pg_name"], sample["room_number"], sample["delivery_address"]))
            delivery_id = cursor.lastrowid
            generated.append({
                "delivery_id": delivery_id, "sample_meal_id": sample["sample_meal_id"],
                "full_name": sample["full_name"], "phone": sample["phone"],
                "meal_type": sample["meal_type"], "food_type": sample["food_type"],
                "pg_name": sample["pg_name"], "room_number": sample["room_number"],
                "delivery_address": sample["delivery_address"], "delivery_status": "PENDING"
            })

        connection.commit()

        return {
            "success": True,
            "delivery_date": delivery_date,
            "generated_count": len(generated),
            "skipped_count": len(skipped),
            "generated": generated,
            "skipped": skipped
        }

    except mysql.connector.Error as error:

        if connection:
            connection.rollback()

        return {
            "success": False,
            "error": str(error)
        }

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


# --------------------------------------------------
# GET DELIVERY LIST
# --------------------------------------------------

def get_delivery_list(delivery_date):
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                d.delivery_id,
                d.daily_meal_id,
                d.customer_id,
                c.customer_code,
                COALESCE(c.full_name, sm.full_name) AS full_name,
                COALESCE(c.phone, sm.phone) AS phone,
                COALESCE(mcr.food_type, s.food_type, dm.food_type, sm.food_type) AS food_type,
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
            LEFT JOIN subscriptions s
                ON dm.subscription_id = s.subscription_id
            LEFT JOIN meal_change_requests mcr
                ON mcr.customer_id = dm.customer_id
               AND mcr.subscription_id = dm.subscription_id
               AND mcr.change_date = dm.meal_date
               AND mcr.meal_type = dm.meal_type
               AND mcr.status = 'ACTIVE'
            LEFT JOIN sample_meals sm
                ON d.sample_meal_id = sm.sample_meal_id
            WHERE d.delivery_date = %s
              AND (
                  (d.daily_meal_id IS NULL AND d.sample_meal_id IS NULL
                   AND (d.customer_id IS NULL OR c.status = 'ACTIVE'))
                  OR (d.daily_meal_id IS NOT NULL
                      AND dm.status = 'PLANNED'
                      AND c.status = 'ACTIVE'
                      AND s.status = 'ACTIVE'
                      AND d.delivery_date BETWEEN s.start_date AND s.end_date
                      AND ((d.meal_type = 'BREAKFAST' AND s.selected_breakfast = 1)
                        OR (d.meal_type = 'LUNCH' AND s.selected_lunch = 1
                            AND (s.weekday_lunch_only = 0 OR DAYOFWEEK(d.delivery_date) NOT IN (1, 7)))
                        OR (d.meal_type = 'DINNER' AND s.selected_dinner = 1))
                      AND (d.meal_type <> 'DINNER' OR s.weekday_dinner_only = 0
                           OR DAYOFWEEK(d.delivery_date) NOT IN (1, 7))
                      AND COALESCE(mcr.meal_location, COALESCE(
                          CASE d.meal_type
                              WHEN 'BREAKFAST' THEN s.breakfast_location
                              WHEN 'LUNCH' THEN s.lunch_location
                              WHEN 'DINNER' THEN s.dinner_location
                          END, c.meal_location
                      )) = 'DELIVERY'
                      AND NOT EXISTS (
                  SELECT 1
                  FROM daily_meals absent_meal
                  INNER JOIN absences a
                    ON a.customer_id = absent_meal.customer_id
                   AND a.subscription_id = absent_meal.subscription_id
                   AND a.status = 'ACTIVE'
                   AND absent_meal.meal_date BETWEEN a.start_date AND a.end_date
                  WHERE absent_meal.daily_meal_id = d.daily_meal_id
                    AND ((absent_meal.meal_type = 'BREAKFAST' AND a.breakfast_absent = 1)
                      OR (absent_meal.meal_type = 'LUNCH' AND a.lunch_absent = 1)
                      OR (absent_meal.meal_type = 'DINNER' AND a.dinner_absent = 1))
                      )
                  )
                  OR (d.daily_meal_id IS NULL AND d.sample_meal_id IS NOT NULL
                      AND EXISTS (
                          SELECT 1 FROM sample_meals valid_sample
                          WHERE valid_sample.sample_meal_id = d.sample_meal_id
                            AND valid_sample.status <> 'CANCELLED'
                            AND valid_sample.meal_location = 'DELIVERY'
                      ))
              )
            ORDER BY
                FIELD(d.meal_type, 'BREAKFAST', 'LUNCH', 'DINNER'),
                d.pg_name,
                d.room_number,
                COALESCE(c.full_name, sm.full_name)
        """, (delivery_date,))

        deliveries = cursor.fetchall()

        return {
            "success": True,
            "delivery_date": delivery_date,
            "count": len(deliveries),
            "deliveries": deliveries
        }

    except mysql.connector.Error as error:

        return {
            "success": False,
            "error": str(error)
        }

    finally:

        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()
