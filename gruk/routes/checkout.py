"""Confirm checkout for the authenticated customer."""

from flask import Blueprint, session
from uuid import uuid4
from gruk.presentation import escape_html, html_page
from gruk.security.auth import current_user, require_login
from gruk.security.config import csrf_field

bp = Blueprint("checkout", __name__)


@bp.get("/checkout")
def checkout():
    response = require_login()
    if response is not None:
        return response
    # Also initializes carts saved before checkout request IDs were introduced.
    if 'checkout_id' not in session:
        session['checkout_id'] = uuid4().hex
    return html_page("Checkout", f"""
        <h1>Checkout</h1>
        <p class="gruk-aside">Count gear. Count ears. Then we do business.</p>
        <p>Placing this order as <strong>{escape_html(current_user()['username'])}</strong>.</p>
        <p>Orders ship to the address saved on your customer account.</p>
        <form method="post" action="/order">
            {csrf_field()}
            <input type="submit" value="Place Order">
        </form>
        <p><a href="/showcart">Return to Shopping Cart</a></p>""")
