import mysql.connector
from config import DB_CONFIG


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


def get_meal_lists(meal_date):
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # --------------------------------------------------
        # RESTAURANT MEALS
        # --------------------------------------------------

        cursor.execute("""
            SELECT
                dm.daily_meal_id,
                dm.customer_id,
                c.customer_code,
                c.full_name,
                c.phone,
                c.pg_name,
                c.room_number,
                dm.meal_date,
                dm.meal_type,
                dm.food_type,
                dm.meal_location,
                dm.status,
                dm.notes
            FROM daily_meals dm
            INNER JOIN customers c
                ON dm.customer_id = c.customer_id
            INNER JOIN subscriptions s
                ON dm.subscription_id = s.subscription_id
            WHERE dm.meal_date = %s
              AND dm.meal_location = 'RESTAURANT'
              AND dm.status = 'PLANNED'
              AND c.status = 'ACTIVE'
              AND s.status = 'ACTIVE'
            ORDER BY
                FIELD(dm.meal_type, 'BREAKFAST', 'LUNCH', 'DINNER'),
                c.full_name
        """, (meal_date,))

        restaurant_meals = cursor.fetchall()

        # --------------------------------------------------
        # DELIVERY MEALS
        # --------------------------------------------------

        cursor.execute("""
            SELECT
                dm.daily_meal_id,
                dm.customer_id,
                c.customer_code,
                c.full_name,
                c.phone,
                dm.meal_date,
                dm.meal_type,
                dm.food_type,
                dm.meal_location,
                dm.delivery_pg_name,
                dm.delivery_room_number,
                dm.delivery_address,
                dm.status,
                dm.notes
            FROM daily_meals dm
            INNER JOIN customers c
                ON dm.customer_id = c.customer_id
            INNER JOIN subscriptions s
                ON dm.subscription_id = s.subscription_id
            WHERE dm.meal_date = %s
              AND dm.meal_location = 'DELIVERY'
              AND dm.status = 'PLANNED'
              AND c.status = 'ACTIVE'
              AND s.status = 'ACTIVE'
            ORDER BY
                FIELD(dm.meal_type, 'BREAKFAST', 'LUNCH', 'DINNER'),
                dm.delivery_pg_name,
                dm.delivery_room_number,
                c.full_name
        """, (meal_date,))

        delivery_meals = cursor.fetchall()

        # --------------------------------------------------
        # SUMMARY
        # --------------------------------------------------

        restaurant_count = len(restaurant_meals)
        delivery_count = len(delivery_meals)

        total_meals = restaurant_count + delivery_count

        return {
            "success": True,
            "meal_date": meal_date,
            "restaurant_count": restaurant_count,
            "delivery_count": delivery_count,
            "total_count": total_meals,
            "restaurant_meals": restaurant_meals,
            "delivery_meals": delivery_meals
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
