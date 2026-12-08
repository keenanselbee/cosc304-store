"""Search the current catalogue and render product/cart links."""

from flask import Blueprint, request, current_app, render_template
from gruk.database.connection import get_connection, close_connection
from gruk.database.shop_catalogue import SELLABLE_CATEGORIES, pitches
from gruk.presentation import format_currency, html_page, image_source
from gruk.routes.auction import prepare_shop_visit
from gruk.shop_aftermath import AFTERMATH_STOCK

bp = Blueprint("listprod", __name__)

# Presentation order only. SQL identities, prices and stock stay unchanged.
_DISPLAY_ORDER = {product_id: rank for rank, product_id in enumerate(
    (1, 2, 3, 4, 13, 15, 5, 6, 7, 22, 8, 14, 25, 18, 24))}


def _display_order(product):
    return (SELLABLE_CATEGORIES.index(product.categoryName),
            _DISPLAY_ORDER.get(product.productId, len(_DISPLAY_ORDER)), product.productId)


@bp.get("/listprod")
def list_products():
    prepare_shop_visit()
    name = request.args.get("productName", "")
    category = request.args.get("category", "")
    products = []
    aftermath_products = []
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
        catalogue_sql = sql
        parameters = list(SELLABLE_CATEGORIES)
        if name.strip():
            sql += " AND p.productName LIKE ?"
            parameters.append(f"%{name}%")
        if category:
            sql += " AND c.categoryName = ?"
            parameters.append(category)
        cursor.execute(sql + " ORDER BY p.productId", parameters)
        products = sorted(cursor.fetchall(), key=_display_order)
        # The closed-shop filters stay on this document. Use authoritative SQL
        # prices, including all stock when the ordinary page has a search filter.
        all_products = products
        if name.strip() or category:
            cursor.execute(catalogue_sql + " ORDER BY p.productId", list(SELLABLE_CATEGORIES))
            all_products = sorted(cursor.fetchall(), key=_display_order)
        damaged = {item['id']: item for item in AFTERMATH_STOCK}
        aftermath_products = [dict(damaged[p.productId], name=p.productName,
            category=p.categoryName, price=p.productPrice) for p in all_products if p.productId in damaged]
    except Exception:
        current_app.logger.exception("Unable to list products")
        error = "Unable to search products"
        status = 500
    finally:
        close_connection(connection, cursor)

    # the template links names to details and uses the actual cart values
    body = render_template("shop.html", name=name, category=category, products=products,
                           categories=SELLABLE_CATEGORIES, pitches=pitches(), aftermath_stock=aftermath_products,
                           error=error, format_currency=format_currency, image_source=image_source)
    return html_page("Shop", body, shop=True), status
