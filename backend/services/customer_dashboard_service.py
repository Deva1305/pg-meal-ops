import mysql.connector

from config import DB_CONFIG


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


def get_customer_dashboard(customer_id):

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # ==================================================
        # CUSTOMER
        # ==================================================

        cursor.execute("""
            SELECT
                customer_id,
                customer_code,
                full_name,
                phone,
                email,
                pg_name,
                room_number,
                address,
                food_type,
                meal_location,
                status,
                created_at,
                updated_at
            FROM customers
            WHERE customer_id = %s
        """, (customer_id,))

        customer = cursor.fetchone()

        if not customer:
            return None


        # ==================================================
        # ACTIVE SUBSCRIPTION
        # ==================================================

        cursor.execute("""
            SELECT
                s.subscription_id,
                s.plan_id,
                mp.plan_name,
                mp.meals_per_day,

                s.start_date,
                s.end_date,

                s.food_type,

                s.selected_breakfast,
                s.selected_lunch,
                s.selected_dinner,

                s.monthly_amount,
                s.status,
                s.notes

            FROM subscriptions s

            INNER JOIN meal_plans mp
                ON s.plan_id = mp.plan_id

            WHERE s.customer_id = %s
              AND s.status = 'ACTIVE'

            ORDER BY s.subscription_id DESC

            LIMIT 1
        """, (customer_id,))

        subscription = cursor.fetchone()


        # ==================================================
        # PAYMENT SUMMARY
        # ==================================================

        payment_summary = None

        if subscription:

            cursor.execute("""
                SELECT
                    COALESCE(
                        SUM(
                            CASE
                                WHEN payment_status = 'SUCCESS'
                                THEN amount
                                ELSE 0
                            END
                        ),
                        0
                    ) AS total_paid

                FROM payments

                WHERE subscription_id = %s
            """, (subscription["subscription_id"],))

            payment_result = cursor.fetchone()

            total_paid = float(
                payment_result["total_paid"] or 0
            )

            monthly_amount = float(
                subscription["monthly_amount"] or 0
            )

            balance = max(
                monthly_amount - total_paid,
                0
            )

            if balance <= 0:

                payment_state = "PAID"

            elif total_paid > 0:

                payment_state = "PARTIAL"

            else:

                payment_state = "DUE"


            payment_summary = {
                "monthly_amount": monthly_amount,
                "total_paid": total_paid,
                "balance": balance,
                "payment_state": payment_state
            }


        # ==================================================
        # RECENT PAYMENTS
        # ==================================================

        recent_payments = []

        if subscription:

            cursor.execute("""
                SELECT
                    payment_id,
                    payment_date,
                    amount,
                    payment_method,
                    transaction_reference,
                    payment_status,
                    notes,
                    created_at

                FROM payments

                WHERE customer_id = %s
                  AND subscription_id = %s

                ORDER BY payment_date DESC, payment_id DESC

                LIMIT 10
            """, (
                customer_id,
                subscription["subscription_id"]
            ))

            recent_payments = cursor.fetchall()


        # ==================================================
        # RESULT
        # ==================================================

        return {
            "customer": customer,
            "subscription": subscription,
            "payment_summary": payment_summary,
            "recent_payments": recent_payments
        }


    except mysql.connector.Error as error:

        raise error


    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()