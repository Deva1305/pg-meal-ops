from flask import Blueprint, request, jsonify

from services.payment_service import (
    create_payment,
    get_all_payments,
    get_customer_payments,
    get_payment_summary,
    get_current_balances,
    set_previous_balance
)


payment_bp = Blueprint(
    "payment_bp",
    __name__
)


# --------------------------------------------------
# CREATE PAYMENT
# --------------------------------------------------

@payment_bp.route(
    "/api/payments",
    methods=["POST"]
)
def add_payment():

    data = request.get_json()

    if not data:

        return jsonify({
            "status": "error",
            "message": "Request body is required"
        }), 400

    result = create_payment(data)

    if not result["success"]:

        return jsonify({
            "status": "error",
            "message": result["error"]
        }), 400

    return jsonify({
        "status": "success",
        "message": "Payment created successfully",
        "payment": result["payment"]
    }), 201


# --------------------------------------------------
# GET ALL PAYMENTS
# --------------------------------------------------

@payment_bp.route(
    "/api/payments",
    methods=["GET"]
)
def payments():

    result = get_all_payments()

    if not result["success"]:

        return jsonify({
            "status": "error",
            "message": result["error"]
        }), 500

    return jsonify({
        "status": "success",
        "count": result["count"],
        "payments": result["payments"]
    })


@payment_bp.route("/api/payments/balances", methods=["GET"])
def payment_balances():
    result = get_current_balances()
    if not result["success"]:
        return jsonify({"status": "error", "message": result["error"]}), 500
    return jsonify({"status": "success", "month": result["month"], "balances": result["balances"]})


@payment_bp.route("/api/payments/balances/<int:subscription_id>", methods=["PUT"])
def update_previous_balance(subscription_id):
    data = request.get_json(silent=True) or {}
    try:
        amount = float(data.get("balance_due"))
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "Enter a valid previous balance amount."}), 400
    if amount < 0:
        return jsonify({"status": "error", "message": "Previous balance cannot be negative."}), 400
    result = set_previous_balance(subscription_id, amount)
    if not result["success"]:
        status_code = 404 if result["error"] == "Subscription not found" else 500
        return jsonify({"status": "error", "message": result["error"]}), status_code
    return jsonify({"status": "success", "message": "Previous balance saved."})


# --------------------------------------------------
# GET CUSTOMER PAYMENTS
# --------------------------------------------------

@payment_bp.route(
    "/api/payments/customer/<int:customer_id>",
    methods=["GET"]
)
def customer_payments(customer_id):

    result = get_customer_payments(
        customer_id
    )

    if not result["success"]:

        return jsonify({
            "status": "error",
            "message": result["error"]
        }), 500

    return jsonify({
        "status": "success",
        "customer_id": result["customer_id"],
        "count": result["count"],
        "payments": result["payments"]
    })


# --------------------------------------------------
# GET PAYMENT SUMMARY
# --------------------------------------------------

@payment_bp.route(
    "/api/payments/summary/<int:subscription_id>",
    methods=["GET"]
)
def payment_summary(subscription_id):

    result = get_payment_summary(
        subscription_id
    )

    if not result["success"]:

        return jsonify({
            "status": "error",
            "message": result["error"]
        }), 404

    current_balances = get_current_balances()
    if current_balances["success"]:
        current = next((row for row in current_balances["balances"]
                        if row["subscription_id"] == subscription_id), None)
        if current:
            result["monthly_plan_amount"] = current["monthly_plan_amount"]
            result["delivery_amount"] = current["delivery_amount"]
            result["monthly_amount"] = current["monthly_charge"]
            result["previous_balance"] = current["previous_balance"]
            result["total_paid"] = current["paid_this_month"]
            result["balance"] = current["balance"]
            result["payment_state"] = ("PAID" if current["balance"] <= 0 else
                                        "PARTIAL" if current["paid_this_month"] > 0 else "DUE")

    return jsonify({
        "status": "success",
        "summary": result
    })
