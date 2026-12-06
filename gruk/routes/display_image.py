"""Serve SQL-owned image bytes, using a prebuilt WebP for matching originals."""

from hashlib import sha256
from flask import Blueprint, Response, current_app, request, send_file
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
        if request.accept_mimetypes['image/webp'] > 0:
            variant = current_app.extensions.get('browser_image_variants', {}).get(sha256(image_data).hexdigest())
            if variant and variant.is_file():
                response = send_file(variant, mimetype='image/webp')
                response.vary.add('Accept')
                return response
        image_type = "image/jpeg"
        if image_data.startswith(b"\x89PNG"):
            image_type = "image/png"
        response = Response(image_data, mimetype=image_type)
        response.vary.add('Accept')
        return response
        # --------------------------------
    except Exception:
        current_app.logger.exception("Unable to load database image")
        return "Unable to retrieve product image", 500
    finally:
        close_connection(connection, cursor)
