from flask import Blueprint, request, jsonify

from services.daily_meal_service import generate_daily_meals


daily_meal_bp = Blueprint(
    "daily_meal_bp",
    __name__
)


@daily_meal_bp.route(
    "/api/daily-meals/generate",
    methods=["POST"]
)
def generate_meals():

    data = request.get_json()

    if not data or not data.get("meal_date"):
        return jsonify({
            "status": "error",
            "message": "meal_date is required"
        }), 400

    result = generate_daily_meals(
        data["meal_date"]
    )

    if not result["success"]:
        return jsonify({
            "status": "error",
            "message": result["error"]
        }), 500

    return jsonify({
        "status": "success",
        "message": "Daily meals generated successfully",
        "generated_count": result["generated_count"],
        "skipped_count": result["skipped_count"],
        "generated": result["generated"],
        "skipped": result["skipped"]
    })