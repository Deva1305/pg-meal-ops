import mysql.connector
from datetime import date
from config import DB_CONFIG


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


def _next_month(month):
    return date(month.year + (month.month == 12), 1 if month.month == 12 else month.month + 1, 1)


def get_current_balances():
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT s.subscription_id, s.customer_id, c.customer_code, c.full_name,
                   mp.plan_name, s.start_date, s.end_date, s.monthly_amount,
                   s.delivery_amount, s.balance_due, s.balance_month
            FROM subscriptions s
            INNER JOIN customers c ON c.customer_id = s.customer_id
            INNER JOIN meal_plans mp ON mp.plan_id = s.plan_id
            WHERE s.status = 'ACTIVE' AND c.status = 'ACTIVE'
              AND s.start_date <= CURDATE() AND s.end_date >= CURDATE()
            ORDER BY c.full_name
        """)
        subscriptions = cursor.fetchall()
        current_month = date.today().replace(day=1)
        balances = []
        for item in subscriptions:
            monthly_charge = float(item["monthly_amount"] or 0) + float(item["delivery_amount"] or 0)
            balance = float(item["balance_due"] or 0)
            balance_month = item["balance_month"] or current_month
            if isinstance(balance_month, str):
                balance_month = date.fromisoformat(balance_month[:10]).replace(day=1)
            else:
                balance_month = balance_month.replace(day=1)
            if balance_month > current_month:
                balance_month = current_month

            cursor.execute("""
                SELECT EXTRACT(YEAR_MONTH FROM payment_date) AS paid_month,
                       SUM(amount) AS paid
                FROM payments
                WHERE subscription_id = %s AND payment_status = 'SUCCESS'
                  AND payment_date >= %s AND payment_date < %s
                GROUP BY EXTRACT(YEAR_MONTH FROM payment_date)
            """, (item["subscription_id"], balance_month, _next_month(current_month)))
            paid_by_month = {}
            for payment in cursor.fetchall():
                year, month_number = divmod(int(payment["paid_month"]), 100)
                paid_month = date(year, month_number, 1)
                paid_by_month[paid_month] = float(payment["paid"] or 0)

            month = balance_month
            while month < current_month:
                balance = max(0, balance + monthly_charge - paid_by_month.get(month, 0))
                month = _next_month(month)
            paid_this_month = paid_by_month.get(current_month, 0)
            balances.append({
                "subscription_id": item["subscription_id"],
                "customer_id": item["customer_id"],
                "customer_code": item["customer_code"],
                "full_name": item["full_name"],
                "plan_name": item["plan_name"],
                "monthly_plan_amount": float(item["monthly_amount"] or 0),
                "delivery_amount": float(item["delivery_amount"] or 0),
                "monthly_charge": monthly_charge,
                "previous_balance": balance,
                "paid_this_month": paid_this_month,
                "balance": max(0, balance + monthly_charge - paid_this_month),
                "balance_month": balance_month.isoformat()
            })
        return {"success": True, "month": current_month.isoformat(), "balances": balances}
    except mysql.connector.Error as error:
        return {"success": False, "error": str(error)}
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def set_previous_balance(subscription_id, amount):
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        month_start = date.today().replace(day=1)
        cursor.execute("""
            UPDATE subscriptions
            SET balance_due = %s, balance_month = %s
            WHERE subscription_id = %s
        """, (amount, month_start, subscription_id))
        if cursor.rowcount == 0:
            cursor.execute("SELECT subscription_id FROM subscriptions WHERE subscription_id = %s", (subscription_id,))
            if not cursor.fetchone():
                connection.rollback()
                return {"success": False, "error": "Subscription not found"}
        connection.commit()
        return {"success": True}
    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        return {"success": False, "error": str(error)}
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# --------------------------------------------------
# CREATE PAYMENT
# --------------------------------------------------

def create_payment(data):

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        customer_id = data.get("customer_id")
        subscription_id = data.get("subscription_id")
        payment_date = data.get("payment_date")
        amount = data.get("amount")
        payment_method = data.get("payment_method")
        transaction_reference = data.get("transaction_reference")
        payment_status = data.get("payment_status", "SUCCESS")
        notes = data.get("notes")

        # --------------------------------------------------
        # REQUIRED FIELDS
        # --------------------------------------------------

        if not customer_id:
            return {
                "success": False,
                "error": "customer_id is required"
            }

        if not subscription_id:
            return {
                "success": False,
                "error": "subscription_id is required"
            }

        if not payment_date:
            return {
                "success": False,
                "error": "payment_date is required"
            }

        if amount is None:
            return {
                "success": False,
                "error": "amount is required"
            }

        if not payment_method:
            return {
                "success": False,
                "error": "payment_method is required"
            }

        # --------------------------------------------------
        # VALIDATE CUSTOMER + SUBSCRIPTION
        # --------------------------------------------------

        cursor.execute("""
            SELECT
                s.subscription_id,
                s.customer_id,
                s.monthly_amount,
                s.status,
                c.full_name,
                c.customer_code
            FROM subscriptions s
            INNER JOIN customers c
                ON s.customer_id = c.customer_id
            WHERE s.subscription_id = %s
              AND s.customer_id = %s
        """, (
            subscription_id,
            customer_id
        ))

        subscription = cursor.fetchone()

        if not subscription:

            return {
                "success": False,
                "error": "Customer subscription not found"
            }

        # --------------------------------------------------
        # VALIDATE PAYMENT METHOD
        # --------------------------------------------------

        allowed_methods = [
            "CASH",
            "UPI",
            "CARD",
            "BANK_TRANSFER",
            "OTHER"
        ]

        if payment_method not in allowed_methods:

            return {
                "success": False,
                "error": "Invalid payment method"
            }

        # --------------------------------------------------
        # VALIDATE PAYMENT STATUS
        # --------------------------------------------------

        allowed_statuses = [
            "SUCCESS",
            "PENDING",
            "FAILED",
            "REFUNDED"
        ]

        if payment_status not in allowed_statuses:

            return {
                "success": False,
                "error": "Invalid payment status"
            }

        # --------------------------------------------------
        # INSERT PAYMENT
        # --------------------------------------------------

        cursor.execute("""
            INSERT INTO payments (
                customer_id,
                subscription_id,
                payment_date,
                amount,
                payment_method,
                transaction_reference,
                payment_status,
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
                %s
            )
        """, (
            customer_id,
            subscription_id,
            payment_date,
            amount,
            payment_method,
            transaction_reference,
            payment_status,
            notes
        ))

        payment_id = cursor.lastrowid

        connection.commit()

        # --------------------------------------------------
        # GET CREATED PAYMENT
        # --------------------------------------------------

        cursor.execute("""
            SELECT
                p.payment_id,
                p.customer_id,
                p.subscription_id,
                c.customer_code,
                c.full_name,
                p.payment_date,
                p.amount,
                p.payment_method,
                p.transaction_reference,
                p.payment_status,
                p.notes,
                p.created_at,
                p.updated_at
            FROM payments p
            INNER JOIN customers c
                ON p.customer_id = c.customer_id
            WHERE p.payment_id = %s
        """, (payment_id,))

        payment = cursor.fetchone()

        return {
            "success": True,
            "payment": payment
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
# GET ALL PAYMENTS
# --------------------------------------------------

def get_all_payments():

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                p.payment_id,
                p.customer_id,
                p.subscription_id,
                c.customer_code,
                c.full_name,
                p.payment_date,
                p.amount,
                p.payment_method,
                p.transaction_reference,
                p.payment_status,
                p.notes,
                p.created_at,
                p.updated_at
            FROM payments p
            INNER JOIN customers c
                ON p.customer_id = c.customer_id
            ORDER BY
                p.payment_date DESC,
                p.payment_id DESC
        """)

        payments = cursor.fetchall()

        return {
            "success": True,
            "count": len(payments),
            "payments": payments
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


# --------------------------------------------------
# GET CUSTOMER PAYMENTS
# --------------------------------------------------

def get_customer_payments(customer_id):

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                p.payment_id,
                p.customer_id,
                p.subscription_id,
                c.customer_code,
                c.full_name,
                p.payment_date,
                p.amount,
                p.payment_method,
                p.transaction_reference,
                p.payment_status,
                p.notes,
                p.created_at,
                p.updated_at
            FROM payments p
            INNER JOIN customers c
                ON p.customer_id = c.customer_id
            WHERE p.customer_id = %s
            ORDER BY
                p.payment_date DESC,
                p.payment_id DESC
        """, (customer_id,))

        payments = cursor.fetchall()

        return {
            "success": True,
            "customer_id": customer_id,
            "count": len(payments),
            "payments": payments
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


# --------------------------------------------------
# PAYMENT SUMMARY
# --------------------------------------------------

def get_payment_summary(subscription_id):

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # --------------------------------------------------
        # SUBSCRIPTION
        # --------------------------------------------------

        cursor.execute("""
            SELECT
                s.subscription_id,
                s.customer_id,
                s.start_date,
                s.end_date,
                s.monthly_amount,
                s.status,
                c.customer_code,
                c.full_name
            FROM subscriptions s
            INNER JOIN customers c
                ON s.customer_id = c.customer_id
            WHERE s.subscription_id = %s
        """, (subscription_id,))

        subscription = cursor.fetchone()

        if not subscription:

            return {
                "success": False,
                "error": "Subscription not found"
            }

        # --------------------------------------------------
        # PAYMENTS
        # --------------------------------------------------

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
                ) AS total_paid,

                COALESCE(
                    SUM(
                        CASE
                            WHEN payment_status = 'PENDING'
                            THEN amount
                            ELSE 0
                        END
                    ),
                    0
                ) AS pending_amount,

                COALESCE(
                    SUM(
                        CASE
                            WHEN payment_status = 'REFUNDED'
                            THEN amount
                            ELSE 0
                        END
                    ),
                    0
                ) AS refunded_amount

            FROM payments
            WHERE subscription_id = %s
        """, (subscription_id,))

        payment_totals = cursor.fetchone()

        monthly_amount = float(
            subscription["monthly_amount"]
        )

        total_paid = float(
            payment_totals["total_paid"]
        )

        pending_amount = float(
            payment_totals["pending_amount"]
        )

        refunded_amount = float(
            payment_totals["refunded_amount"]
        )

        balance = monthly_amount - total_paid

        if balance < 0:
            balance = 0

        if total_paid >= monthly_amount:
            payment_state = "PAID"
        elif total_paid > 0:
            payment_state = "PARTIAL"
        else:
            payment_state = "DUE"

        return {
            "success": True,
            "subscription_id": subscription_id,
            "customer_id": subscription["customer_id"],
            "customer_code": subscription["customer_code"],
            "full_name": subscription["full_name"],
            "start_date": subscription["start_date"],
            "end_date": subscription["end_date"],
            "monthly_amount": monthly_amount,
            "total_paid": total_paid,
            "pending_amount": pending_amount,
            "refunded_amount": refunded_amount,
            "balance": balance,
            "payment_state": payment_state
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
