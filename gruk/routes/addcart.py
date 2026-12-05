"""Provided route: add a product from the search results to the session cart."""

import re
from uuid import uuid4
from flask import Blueprint, redirect, request, session, url_for, current_app, abort
from gruk.database.connection import get_connection
from gruk.database.shop_catalogue import SELLABLE_CATEGORIES
from gruk.presentation import html_page
from gruk.security.config import require_csrf
from gruk.security.limits import require_limit

MAX_CART_ITEMS = 20
MAX_ITEM_QUANTITY = 99

bp = Blueprint("addcart", __name__)


@bp.post("/addcart")
def add_to_cart():
    require_csrf()
    require_limit('cart')
    product_id = request.form.get("id", "")
    if not re.fullmatch(r"[1-9][0-9]{0,9}", product_id) or int(product_id) > 2147483647:
        return ('Invalid product information. <a href="/listprod">Return to products</a>', 400)

    # keep retired gear out of new carts
    connection = None
    try:
        connection = get_connection()
        row = connection.cursor().execute(
            "SELECT p.productName, p.productPrice, c.categoryName "
            "FROM product p JOIN category c ON p.categoryId = c.categoryId "
            "WHERE p.productId = ?", [int(product_id)]).fetchone()
        if row is None:
            return html_page("Missing Product", "<h1>Product not found</h1>"), 404
        name, price, category = row
        if category not in SELLABLE_CATEGORIES:
            return html_page("Past Stock", "<h1>This item is no longer offered</h1>"
                             '<p><a href="/listprod">Browse current gear</a></p>'), 400
        if price is None or price < 0:
            return html_page("Cart Error", "<h1>This item is unavailable</h1>"), 400
    except Exception:
        current_app.logger.exception("Unable to check product availability")
        return html_page("Cart Error", "<h1>Unable to add this item</h1>"
                         '<p><a href="/listprod">Return to products</a></p>'), 500
    finally:
        if connection is not None:
            connection.close()

    # Flask stores the cart in a signed browser session cookie. Reassign the
    # mapping so Flask persists changes to nested session values.
    cart = dict(session.get("productList", {}))
    if product_id in cart:
        product = dict(cart[product_id])
        if product["quantity"] >= MAX_ITEM_QUANTITY:
            abort(400, description=f'Limit {MAX_ITEM_QUANTITY} of each item per cart.')
        product["quantity"] = int(product["quantity"]) + 1
    else:
        if len(cart) >= MAX_CART_ITEMS:
            abort(400, description=f'Limit {MAX_CART_ITEMS} different items per cart.')
        product = {"id": product_id, "name": name, "price": str(price), "quantity": 1}
    cart[product_id] = product
    session["productList"] = cart
    session['checkout_id'] = uuid4().hex
    return redirect(url_for("showcart.show_cart"))
