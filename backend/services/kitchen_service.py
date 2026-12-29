import mysql.connector
from config import DB_CONFIG


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


def generate_kitchen_preparation(preparation_date):
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        meal_types = ["BREAKFAST", "LUNCH", "DINNER"]
        results = []

        for meal_type in meal_types:

            cursor.execute("""
                SELECT
                    SUM(
                        CASE
                            WHEN food_type = 'VEG'
                            AND meal_location = 'RESTAURANT'
                            THEN 1 ELSE 0
                        END
                    ) AS veg_restaurant_count,

                    SUM(
                        CASE
                            WHEN food_type = 'VEG'
                            AND meal_location = 'DELIVERY'
                            THEN 1 ELSE 0
                        END
                    ) AS veg_delivery_count,

                    SUM(
                        CASE
                            WHEN food_type = 'NON_VEG'
                            AND meal_location = 'RESTAURANT'
                            THEN 1 ELSE 0
                        END
                    ) AS non_veg_restaurant_count,

                    SUM(
                        CASE
                            WHEN food_type = 'NON_VEG'
                            AND meal_location = 'DELIVERY'
                            THEN 1 ELSE 0
                        END
                    ) AS non_veg_delivery_count

                FROM daily_meals
                WHERE meal_date = %s
                  AND meal_type = %s
                  AND status = 'PLANNED'
            """, (preparation_date, meal_type))

            row = cursor.fetchone()

            veg_restaurant = row["veg_restaurant_count"] or 0
            veg_delivery = row["veg_delivery_count"] or 0
            non_veg_restaurant = row["non_veg_restaurant_count"] or 0
            non_veg_delivery = row["non_veg_delivery_count"] or 0

            total_veg = veg_restaurant + veg_delivery
            total_non_veg = non_veg_restaurant + non_veg_delivery
            total_meals = total_veg + total_non_veg

            cursor.execute("""
                INSERT INTO kitchen_preparation (
                    preparation_date,
                    meal_type,
                    veg_restaurant_count,
                    veg_delivery_count,
                    non_veg_restaurant_count,
                    non_veg_delivery_count,
                    total_veg_count,
                    total_non_veg_count,
                    total_meal_count,
                    preparation_status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'PENDING')
                ON DUPLICATE KEY UPDATE
                    veg_restaurant_count = VALUES(veg_restaurant_count),
                    veg_delivery_count = VALUES(veg_delivery_count),
                    non_veg_restaurant_count = VALUES(non_veg_restaurant_count),
                    non_veg_delivery_count = VALUES(non_veg_delivery_count),
                    total_veg_count = VALUES(total_veg_count),
                    total_non_veg_count = VALUES(total_non_veg_count),
                    total_meal_count = VALUES(total_meal_count)
            """, (
                preparation_date,
                meal_type,
                veg_restaurant,
                veg_delivery,
                non_veg_restaurant,
                non_veg_delivery,
                total_veg,
                total_non_veg,
                total_meals
            ))

            results.append({
                "meal_type": meal_type,
                "veg_restaurant_count": veg_restaurant,
                "veg_delivery_count": veg_delivery,
                "non_veg_restaurant_count": non_veg_restaurant,
                "non_veg_delivery_count": non_veg_delivery,
                "total_veg_count": total_veg,
                "total_non_veg_count": total_non_veg,
                "total_meal_count": total_meals
            })

        connection.commit()

        return {
            "success": True,
            "preparation_date": preparation_date,
            "results": results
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