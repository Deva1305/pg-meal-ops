from flask import Blueprint, request, jsonify
import mysql.connector

from config import DB_CONFIG


customer_bp = Blueprint("customer_bp", __name__)


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


# GET ALL CUSTOMERS
@customer_bp.route("/api/customers", methods=["GET"])
def get_customers():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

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
            ORDER BY customer_id DESC
        """)

        customers = cursor.fetchall()

        return jsonify({
            "status": "success",
            "count": len(customers),
            "customers": customers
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


# GET CUSTOMER BY ID
@customer_bp.route("/api/customers/<int:customer_id>", methods=["GET"])
def get_customer(customer_id):
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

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
            return jsonify({
                "status": "error",
                "message": "Customer not found"
            }), 404

        return jsonify({
            "status": "success",
            "customer": customer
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


# CREATE CUSTOMER
@customer_bp.route("/api/customers", methods=["POST"])
def create_customer():
    connection = None
    cursor = None

    try:
        data = request.get_json()

        required_fields = [
            "customer_code",
            "full_name",
            "phone",
            "food_type"
        ]

        missing_fields = [
            field for field in required_fields
            if not data.get(field)
        ]

        if missing_fields:
            return jsonify({
                "status": "error",
                "message": "Missing required fields",
                "fields": missing_fields
            }), 400

        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
            INSERT INTO customers (
                customer_code,
                full_name,
                phone,
                email,
                pg_name,
                room_number,
                address,
                food_type,
                meal_location,
                status
            )
            VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
        """

        values = (
            data["customer_code"],
            data["full_name"],
            data["phone"],
            data.get("email"),
            data.get("pg_name"),
            data.get("room_number"),
            data.get("address"),
            data["food_type"],
            data.get("meal_location", "RESTAURANT"),
            data.get("status", "ACTIVE")
        )

        cursor.execute(query, values)
        connection.commit()

        new_customer_id = cursor.lastrowid

        return jsonify({
            "status": "success",
            "message": "Customer created successfully",
            "customer_id": new_customer_id
        }), 201

    except mysql.connector.IntegrityError as error:
        if connection:
            connection.rollback()

        return jsonify({
            "status": "error",
            "message": "Customer code already exists or violates a database constraint"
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


# UPDATE CUSTOMER
@customer_bp.route("/api/customers/<int:customer_id>", methods=["PUT"])
def update_customer(customer_id):
    connection = None
    cursor = None

    try:
        data = request.get_json()

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            "SELECT customer_id FROM customers WHERE customer_id = %s",
            (customer_id,)
        )

        if not cursor.fetchone():
            return jsonify({
                "status": "error",
                "message": "Customer not found"
            }), 404

        query = """
            UPDATE customers
            SET
                full_name = %s,
                phone = %s,
                email = %s,
                pg_name = %s,
                room_number = %s,
                address = %s,
                food_type = %s,
                meal_location = %s,
                status = %s
            WHERE customer_id = %s
        """

        customer_status = str(data.get("status", "ACTIVE")).upper()
        if customer_status not in ("ACTIVE", "INACTIVE"):
            return jsonify({"status": "error", "message": "Customer status must be ACTIVE or INACTIVE."}), 400

        values = (
            data.get("full_name"),
            data.get("phone"),
            data.get("email"),
            data.get("pg_name"),
            data.get("room_number"),
            data.get("address"),
            data.get("food_type"),
            data.get("meal_location", "RESTAURANT"),
            customer_status,
            customer_id
        )

        cursor.execute(query, values)

        if customer_status == "INACTIVE":
            # Deactivation is shared across the customer's subscription and
            # today's/future planned meal and delivery records.
            cursor.execute("""
                UPDATE subscriptions
                SET status = 'PAUSED'
                WHERE customer_id = %s AND status = 'ACTIVE'
            """, (customer_id,))
            cursor.execute("""
                UPDATE deliveries d
                INNER JOIN daily_meals dm ON dm.daily_meal_id = d.daily_meal_id
                SET d.delivery_status = 'CANCELLED'
                WHERE dm.customer_id = %s
                  AND dm.meal_date >= CURDATE()
                  AND dm.status = 'PLANNED'
                  AND d.delivery_status IN ('PENDING', 'PACKED')
            """, (customer_id,))
            cursor.execute("""
                UPDATE daily_meals dm
                SET dm.status = 'CANCELLED'
                WHERE dm.customer_id = %s
                  AND dm.meal_date >= CURDATE()
                  AND dm.status = 'PLANNED'
                  AND NOT EXISTS (
                      SELECT 1 FROM deliveries d
                      WHERE d.daily_meal_id = dm.daily_meal_id
                        AND d.delivery_status IN ('OUT_FOR_DELIVERY', 'DELIVERED', 'FAILED')
                  )
            """, (customer_id,))

        connection.commit()

        return jsonify({
            "status": "success",
            "message": "Customer updated successfully"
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


# DELETE CUSTOMER
@customer_bp.route("/api/customers/<int:customer_id>", methods=["DELETE"])
def delete_customer(customer_id):
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            "SELECT customer_id FROM customers WHERE customer_id = %s",
            (customer_id,)
        )

        if not cursor.fetchone():
            return jsonify({
                "status": "error",
                "message": "Customer not found"
            }), 404

        cursor.execute(
            "DELETE FROM customers WHERE customer_id = %s",
            (customer_id,)
        )

        connection.commit()

        return jsonify({
            "status": "success",
            "message": "Customer deleted successfully"
        })

    except mysql.connector.IntegrityError:
        if connection:
            connection.rollback()

        return jsonify({
            "status": "error",
            "message": "Cannot delete this customer because related records exist. Deactivate the customer instead."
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
