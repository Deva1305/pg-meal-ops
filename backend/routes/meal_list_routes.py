from flask import Blueprint, request, jsonify
from services.meal_list_service import get_meal_lists


meal_list_bp = Blueprint("meal_list_bp", __name__)


@meal_list_bp.route("/api/meal-lists", methods=["GET"])
def meal_lists():

    meal_date = request.args.get("date")

    if not meal_date:
        return jsonify({
            "status": "error",
            "message": "date parameter is required"
        }), 400

    result = get_meal_lists(meal_date)

    if not result["success"]:
        return jsonify({
            "status": "error",
            "message": result["error"]
        }), 500

    return jsonify({
        "status": "success",
        "meal_date": result["meal_date"],
        "summary": {
            "restaurant_count": result["restaurant_count"],
            "delivery_count": result["delivery_count"],
            "total_count": result["total_count"]
        },
        "restaurant_meals": result["restaurant_meals"],
        "delivery_meals": result["delivery_meals"]
    })