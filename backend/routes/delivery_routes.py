from flask import Blueprint, request, jsonify

from services.delivery_service import (
    generate_deliveries,
    get_delivery_list
)


delivery_bp = Blueprint("delivery_bp", __name__)


# --------------------------------------------------
# GENERATE DELIVERIES
# --------------------------------------------------

@delivery_bp.route("/api/deliveries/generate", methods=["POST"])
def generate_delivery_records():

    data = request.get_json()

    if not data or not data.get("delivery_date"):

        return jsonify({
            "status": "error",
            "message": "delivery_date is required"
        }), 400

    result = generate_deliveries(
        data["delivery_date"]
    )

    if not result["success"]:

        return jsonify({
            "status": "error",
            "message": result["error"]
        }), 500

    return jsonify({
        "status": "success",
        "message": "Delivery records generated successfully",
        "delivery_date": result["delivery_date"],
        "generated_count": result["generated_count"],
        "skipped_count": result["skipped_count"],
        "generated": result["generated"],
        "skipped": result["skipped"]
    })


# --------------------------------------------------
# GET DELIVERY LIST
# --------------------------------------------------

@delivery_bp.route("/api/deliveries", methods=["GET"])
def deliveries():

    delivery_date = request.args.get("date")

    if not delivery_date:

        return jsonify({
            "status": "error",
            "message": "date parameter is required"
        }), 400

    result = get_delivery_list(
        delivery_date
    )

    if not result["success"]:

        return jsonify({
            "status": "error",
            "message": result["error"]
        }), 500

    return jsonify({
        "status": "success",
        "delivery_date": result["delivery_date"],
        "count": result["count"],
        "deliveries": result["deliveries"]
    })