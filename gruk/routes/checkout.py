"""Confirm checkout for the authenticated customer."""

from flask import Blueprint, session, request, redirect, url_for, abort
from uuid import uuid4
from gruk.presentation import escape_html, html_page
from gruk.security.auth import current_user, require_login
from gruk.security.config import csrf_field, require_csrf
from gruk.database.connection import get_connection

bp = Blueprint("checkout", __name__)


@bp.get("/checkout")
def checkout():
    response = require_login()
    if response is not None:
        return response
    # Also initializes carts saved before checkout request IDs were introduced.
    if 'checkout_id' not in session:
        session['checkout_id'] = uuid4().hex
    connection = get_connection()
    try:
        address = connection.cursor().execute('SELECT address,city,state,postalCode,country FROM customer WHERE customerId=?', current_user()['id']).fetchone()
    finally:
        connection.close()
    if not address or not all(address):
        fields = ''.join(f'<p><label>{label} <input name="{field}" maxlength="{limit}" required></label></p>'
                         for field, label, limit in ADDRESS_FIELDS)
        return html_page('Shipping details', '<h1>Shipping details</h1><p>Use fictional details for this class demo.</p>'
                         '<form method="post" action="/checkout/address">' + csrf_field() + fields +
                         '<button type="submit">Save and continue</button></form>')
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


ADDRESS_FIELDS = (('address', 'Street address', 50), ('city', 'City', 40),
                  ('state', 'Province or state', 20), ('postalCode', 'Postal code', 20), ('country', 'Country', 40))


@bp.post('/checkout/address')
def save_address():
    require_csrf()
    response = require_login()
    if response is not None:
        return response
    values = [request.form.get(field, '').strip() for field, _, _ in ADDRESS_FIELDS]
    if any(not value or len(value) > limit for value, (_, _, limit) in zip(values, ADDRESS_FIELDS)):
        abort(400, description='Complete each shipping field within its length limit.')
    connection = get_connection()
    try:
        connection.cursor().execute('UPDATE customer SET address=?,city=?,state=?,postalCode=?,country=? WHERE customerId=?',
                                    *values, current_user()['id'])
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return redirect(url_for('checkout.checkout'), code=303)
