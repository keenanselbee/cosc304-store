"""Lab 8/9: show information and order history for the currently logged-in customer."""

from flask import Blueprint, current_app, session, request, render_template, redirect, url_for
from gruk.database.connection import get_connection
from gruk.presentation import escape_html, format_currency, html_page
from gruk.security.auth import current_user, require_login, renew_session
from gruk.security.config import require_csrf
from gruk.security.limits import require_limit
from gruk.security.guests import claim_guest
from gruk.security.registration import RegistrationError

bp = Blueprint("customer", __name__)


@bp.route('/customer/keep', methods=['GET', 'POST'])
def keep_account():
    if request.method == 'POST':
        require_csrf()
    response = require_login()
    if response is not None:
        return response
    user = current_user()
    error = None
    if request.method == 'POST':
        require_limit('register')
        try:
            row = claim_guest(user['id'], request.form.get('password'), request.form.get('confirmation'))
            renew_session(row)
            return redirect(url_for('customer.customer_information', saved=1), code=303)
        except RegistrationError as exc:
            error = str(exc)
    return html_page('Keep this account', render_template('keep-account.html', user=user, error=error)), 422 if error else 200


def _format_order_date(order_date):
    if order_date is None:
        return ""
    if hasattr(order_date, "strftime"):
        return order_date.strftime("%Y-%m-%d %H:%M")
    return str(order_date)


@bp.get("/customer")
def customer_information():
    redirect_response = require_login()  # logged in returns None
    if redirect_response is not None:
        return redirect_response

    authenticated_id = current_user()['id']
    connection = None
    cursor = None
    navigation = '<p><a href="/">Back to Shop</a></p>'

    try:
        connection = get_connection()
        cursor = connection.cursor()

        customer_query = """SELECT customerId, firstName, lastName, email, phonenum,
                                   address, city, state, postalCode, country, userid
                            FROM customer
                            WHERE customerId = ?"""
        cursor.execute(customer_query, [authenticated_id])
        customer = cursor.fetchone()

        if customer is None:
            return html_page("Customer Information", "<p>Customer info not found</p>" + navigation), 404

        customer_id = customer[0]

        summary_query = """SELECT COUNT(*) AS orderCount,
                                  COALESCE(SUM(totalAmount), 0) AS totalSpent
                           FROM ordersummary
                           WHERE customerId = ?"""
        cursor.execute(summary_query, [customer_id])
        summary_row = cursor.fetchone()
        order_count = int(summary_row[0] or 0) if summary_row else 0
        total_spent = summary_row[1] if summary_row and summary_row[1] is not None else 0

        orders_query = """SELECT TOP 25 orderId, orderDate, totalAmount, shiptoAddress, shiptoCity
                          FROM ordersummary
                          WHERE customerId = ?
                          ORDER BY orderDate DESC, orderId DESC"""
        cursor.execute(orders_query, [customer_id])
        orders = cursor.fetchall()

        labels = [
            "Customer ID", "First name", "Last name", "Email", "Phone",
            "Address", "City", "State or province", "Postal code", "Country", "User ID"
        ]
        parts = ['<h1>Customer Information</h1>']
        if current_user().get('is_guest'):
            parts.append('<p>This quick account is available in this browser while you stay signed in. '
                         '<a href="/customer/keep">Keep this account</a> by adding a password.</p>')
        elif request.args.get('saved') == '1':
            parts.append('<p role="status">Account saved. Use your username and password to sign in again. Your ears and Loot are kept.</p>')
        parts.append('<table border="1">')
        for label, value in zip(labels, customer):
            parts.append(f"<tr><th>{label}</th><td>{escape_html(value)}</td></tr>")
        parts.append("</table>")

        parts.append("<h2>Order History &amp; Spend Summary</h2>")
        parts.append('<table border="1">')
        parts.append(f"<tr><th>Total Orders</th><td>{escape_html(order_count)}</td></tr>")
        parts.append(f"<tr><th>Total Spent</th><td>{format_currency(total_spent)}</td></tr>")
        parts.append("</table>")

        if orders:
            parts.append("<h3>Recent Orders</h3>")
            parts.append('<table border="1">')
            parts.append(
                "<thead><tr><th>Order ID</th><th>Date</th><th>Total</th>"
                "<th>Ship-To Address</th><th>City</th></tr></thead><tbody>"
            )
            for order_id, order_date, total_amount, ship_addr, ship_city in orders:
                parts.append(
                    "<tr>"
                    f"<td>{escape_html(order_id)}</td>"
                    f"<td>{escape_html(_format_order_date(order_date))}</td>"
                    f"<td>{format_currency(total_amount)}</td>"
                    f"<td>{escape_html(ship_addr)}</td>"
                    f"<td>{escape_html(ship_city)}</td>"
                    "</tr>"
                )
            parts.append("</tbody></table>")
            parts.append('<p><a href="/listorder?mine=1">View all your orders</a></p>')
        else:
            parts.append("<p>No orders placed yet.</p>")

        parts.append(navigation)
        return html_page("Customer Information", "".join(parts))
    except Exception:
        current_app.logger.exception("Unable to load customer info")
        return html_page(
            "Customer Information",
            "<p>Unable to load customer info</p>" + navigation
        ), 500
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
