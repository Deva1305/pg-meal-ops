import mysql.connector
from datetime import date

from config import DB_CONFIG


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


def generate_daily_meals(meal_date):
    if isinstance(meal_date, str):
        meal_date = date.fromisoformat(meal_date)
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # --------------------------------------------------
        # 1. Get all active subscriptions for the given date
        # --------------------------------------------------

        cursor.execute("""
            SELECT
                s.subscription_id,
                s.customer_id,
                s.food_type,
                s.selected_breakfast,
                s.selected_lunch,
                s.weekday_lunch_only,
                s.weekday_dinner_only,
                s.selected_dinner,
                s.breakfast_location,
                s.lunch_location,
                s.dinner_location,

                c.meal_location,
                c.pg_name,
                c.room_number,
                c.address

            FROM subscriptions s

            INNER JOIN customers c
                ON s.customer_id = c.customer_id

            WHERE s.status = 'ACTIVE'
              AND %s BETWEEN s.start_date AND s.end_date
              AND c.status = 'ACTIVE'
        """, (meal_date,))

        subscriptions = cursor.fetchall()

        generated = []
        skipped = []

        # --------------------------------------------------
        # 2. Process every active subscription
        # --------------------------------------------------

        for subscription in subscriptions:

            customer_id = subscription["customer_id"]
            subscription_id = subscription["subscription_id"]

            meals = []

            if subscription["selected_breakfast"]:
                meals.append("BREAKFAST")

            if subscription["selected_lunch"]:
                meals.append("LUNCH")

            if subscription["selected_dinner"]:
                meals.append("DINNER")

            # --------------------------------------------------
            # 3. Check each selected meal
            # --------------------------------------------------

            for meal_type in meals:

                # Office lunch schedules run Monday to Friday. Saturday and
                # Sunday lunch are omitted when this subscription opts in.
                if (meal_type == "LUNCH"
                        and subscription.get("weekday_lunch_only")
                        and meal_date.weekday() >= 5):
                    skipped.append({
                        "customer_id": customer_id,
                        "subscription_id": subscription_id,
                        "meal_type": meal_type,
                        "reason": "Weekend lunch excluded by weekly schedule"
                    })
                    continue

                if (meal_type == "DINNER"
                        and subscription.get("weekday_dinner_only")
                        and meal_date.weekday() >= 5):
                    skipped.append({
                        "customer_id": customer_id,
                        "subscription_id": subscription_id,
                        "meal_type": meal_type,
                        "reason": "Weekend dinner excluded by weekly schedule"
                    })
                    continue

                # Check whether daily meal already exists
                cursor.execute("""
                    SELECT daily_meal_id, subscription_id, food_type, status
                    FROM daily_meals
                    WHERE customer_id = %s
                      AND meal_date = %s
                      AND meal_type = %s
                """, (
                    customer_id,
                    meal_date,
                    meal_type
                ))

                existing = cursor.fetchone()

                if existing:
                    # A subscription's food preference can be corrected after
                    # today's meal list was first generated. Refresh only an
                    # existing planned meal that belongs to this subscription,
                    # while retaining any active meal-specific food change.
                    if (existing["subscription_id"] == subscription_id
                            and existing["status"] == "PLANNED"):
                        cursor.execute("""
                            SELECT food_type
                            FROM meal_change_requests
                            WHERE customer_id = %s
                              AND subscription_id = %s
                              AND change_date = %s
                              AND meal_type = %s
                              AND status = 'ACTIVE'
                            LIMIT 1
                        """, (customer_id, subscription_id, meal_date, meal_type))
                        existing_change = cursor.fetchone()
                        expected_food_type = (
                            existing_change["food_type"]
                            if existing_change and existing_change["food_type"]
                            else subscription["food_type"]
                        )
                        if existing["food_type"] != expected_food_type:
                            cursor.execute("""
                                UPDATE daily_meals
                                SET food_type = %s
                                WHERE daily_meal_id = %s
                            """, (expected_food_type, existing["daily_meal_id"]))

                    skipped.append({
                        "customer_id": customer_id,
                        "subscription_id": subscription_id,
                        "meal_type": meal_type,
                        "reason": "Already exists",
                        "daily_meal_id": existing["daily_meal_id"],
                        "food_type_refreshed": (
                            existing["subscription_id"] == subscription_id
                            and existing["status"] == "PLANNED"
                            and existing["food_type"] != expected_food_type
                        ) if existing["subscription_id"] == subscription_id
                            and existing["status"] == "PLANNED" else False
                    })

                    continue

                # --------------------------------------------------
                # 4. Check active absence
                # --------------------------------------------------

                absence_column = {
                    "BREAKFAST": "breakfast_absent",
                    "LUNCH": "lunch_absent",
                    "DINNER": "dinner_absent"
                }[meal_type]

                cursor.execute(f"""
                    SELECT absence_id
                    FROM absences
                    WHERE customer_id = %s
                      AND subscription_id = %s
                      AND status = 'ACTIVE'
                      AND %s BETWEEN start_date AND end_date
                      AND {absence_column} = TRUE
                    LIMIT 1
                """, (
                    customer_id,
                    subscription_id,
                    meal_date
                ))

                absence = cursor.fetchone()

                if absence:
                    skipped.append({
                        "customer_id": customer_id,
                        "subscription_id": subscription_id,
                        "meal_type": meal_type,
                        "reason": "Customer absent",
                        "absence_id": absence["absence_id"]
                    })

                    continue

                # --------------------------------------------------
                # 5. Check temporary meal change
                # --------------------------------------------------

                cursor.execute("""
                    SELECT
                        food_type,
                        meal_location
                    FROM meal_change_requests
                    WHERE customer_id = %s
                      AND subscription_id = %s
                      AND change_date = %s
                      AND meal_type = %s
                      AND status = 'ACTIVE'
                    LIMIT 1
                """, (
                    customer_id,
                    subscription_id,
                    meal_date,
                    meal_type
                ))

                change = cursor.fetchone()

                food_type = subscription["food_type"]
                meal_location = subscription.get(f"{meal_type.lower()}_location") or subscription["meal_location"]

                if change:

                    if change["food_type"]:
                        food_type = change["food_type"]

                    if change["meal_location"]:
                        meal_location = change["meal_location"]

                # --------------------------------------------------
                # 6. Delivery information
                # --------------------------------------------------

                delivery_address = None
                delivery_pg_name = None
                delivery_room_number = None

                if meal_location == "DELIVERY":

                    delivery_address = subscription["address"]
                    delivery_pg_name = subscription["pg_name"]
                    delivery_room_number = subscription["room_number"]

                # --------------------------------------------------
                # 7. Insert daily meal
                # --------------------------------------------------

                cursor.execute("""
                    INSERT INTO daily_meals (
                        customer_id,
                        subscription_id,
                        meal_date,
                        meal_type,
                        food_type,
                        meal_location,
                        status,
                        delivery_address,
                        delivery_pg_name,
                        delivery_room_number
                    )
                    VALUES (
                        %s, %s, %s, %s, %s,
                        %s, 'PLANNED',
                        %s, %s, %s
                    )
                """, (
                    customer_id,
                    subscription_id,
                    meal_date,
                    meal_type,
                    food_type,
                    meal_location,
                    delivery_address,
                    delivery_pg_name,
                    delivery_room_number
                ))

                generated.append({
                    "daily_meal_id": cursor.lastrowid,
                    "customer_id": customer_id,
                    "subscription_id": subscription_id,
                    "meal_date": str(meal_date),
                    "meal_type": meal_type,
                    "food_type": food_type,
                    "meal_location": meal_location
                })

        connection.commit()

        return {
            "success": True,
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

        if connection:
            connection.close()
