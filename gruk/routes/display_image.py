"""Serve a product's database image as a PNG or JPEG response."""

from flask import Blueprint, Response, current_app, request
from gruk.database.connection import get_connection, close_connection

bp = Blueprint("display_image", __name__)


@bp.get("/displayImage")
def display_image():
    raw_id = request.args.get("id", "")
    try:
        product_id = int(raw_id)
        if product_id <= 0 or product_id > 2147483647:
            raise ValueError()
    except ValueError:
        return "Invalid product ID", 400

    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        # The ? placeholder is a bound SQL parameter, not string substitution.
        cursor.execute("SELECT productImage FROM product WHERE productId = ?", product_id)
        row = cursor.fetchone()
        if row is None:
            return "Product not found", 404
        if row[0] is None:
            return "No database image for this product", 404

        # --------------------------------
        # send the image
        image_data = bytes(row[0])
        image_type = "image/jpeg"
        if image_data.startswith(b"\x89PNG"):
            image_type = "image/png"
        return Response(image_data, mimetype=image_type)
        # --------------------------------
    except Exception:
        current_app.logger.exception("Unable to load database image")
        return "Unable to retrieve product image", 500
    finally:
        close_connection(connection, cursor)
