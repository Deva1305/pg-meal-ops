from flask import Blueprint, jsonify
import mysql.connector

from services.customer_dashboard_service import get_customer_dashboard


customer_dashboard_bp = Blueprint(
    "customer_dashboard_bp",
    __name__
)


# ==================================================
# GET CUSTOMER DASHBOARD
# ==================================================

@customer_dashboard_bp.route(
    "/api/customers/<int:customer_id>/dashboard",
    methods=["GET"]
)
def customer_dashboard(customer_id):

    try:

        dashboard = get_customer_dashboard(customer_id)

        if dashboard is None:

            return jsonify({
                "status": "error",
                "message": "Customer not found"
            }), 404

        return jsonify({
            "status": "success",
            "dashboard": dashboard
        })


    except mysql.connector.Error as error:

        return jsonify({
            "status": "error",
            "message": str(error)
        }), 500


    except Exception as error:

        return jsonify({
            "status": "error",
            "message": str(error)
        }), 500