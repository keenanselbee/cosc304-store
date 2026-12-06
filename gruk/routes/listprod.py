"""Search the current catalogue and render product/cart links."""

from flask import Blueprint, request, current_app, render_template
from gruk.database.connection import get_connection, close_connection
from gruk.database.shop_catalogue import SELLABLE_CATEGORIES, pitches
from gruk.presentation import format_currency, html_page, image_source
from gruk.routes.auction import prepare_shop_visit
from gruk.shop_aftermath import AFTERMATH_STOCK

bp = Blueprint("listprod", __name__)


@bp.get("/listprod")
def list_products():
    prepare_shop_visit()
    name = request.args.get("productName", "")
    category = request.args.get("category", "")
    products = []
    error = None
    status = 200
    connection = None
    cursor = None
    try:
        if category and category not in SELLABLE_CATEGORIES:
            return html_page("Product Search", "<h1>Unknown category</h1>"
                             '<p><a href="/listprod">Browse all gear</a></p>'), 400
        connection = get_connection()
        cursor = connection.cursor()
        sql = """SELECT p.productId, p.productName, p.productPrice, p.productImageURL, c.categoryName
                 FROM product p JOIN category c ON p.categoryId = c.categoryId
                 WHERE c.categoryName IN (?, ?, ?, ?, ?)"""
        parameters = list(SELLABLE_CATEGORIES)
        if name.strip():
            sql += " AND p.productName LIKE ?"
            parameters.append(f"%{name}%")
        if category:
            sql += " AND c.categoryName = ?"
            parameters.append(category)
        cursor.execute(sql + " ORDER BY p.productId", parameters)
        products = cursor.fetchall()
    except Exception:
        current_app.logger.exception("Unable to list products")
        error = "Unable to search products"
        status = 500
    finally:
        close_connection(connection, cursor)

    # the template links names to details and uses the actual cart values
    body = render_template("shop.html", name=name, category=category, products=products,
                           categories=SELLABLE_CATEGORIES, pitches=pitches(), aftermath_stock=AFTERMATH_STOCK,
                           error=error, format_currency=format_currency, image_source=image_source)
    return html_page("Shop", body, shop=True), status
