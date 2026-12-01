"""Question 1 (10 marks): list all orders and their ordered products."""

from flask import Blueprint, current_app, request, abort, url_for
from gruk.database.connection import get_connection
from gruk.presentation import escape_html, format_currency, html_page
from gruk.security.auth import current_user, require_login

bp = Blueprint("listorder", __name__)


@bp.get("/listorder")
def list_orders():
    response = require_login()
    if response is not None:
        return response
    user = current_user()
    page_text = request.args.get('page', '1')
    if not page_text.isascii() or not page_text.isdigit() or len(page_text) > 5 or not 1 <= int(page_text) <= 10000:
        abort(400, description='Invalid order page.')
    page = int(page_text)
    own_orders = not user['is_admin'] or request.args.get('mine') == '1'
    connection = None
    try:
        connection = get_connection()
        cursor = connection.cursor()

        sql = """
            SELECT o.orderId, o.orderDate, o.customerId,
                   c.firstName, c.lastName, o.totalAmount
            FROM ordersummary o
            LEFT JOIN customer c ON o.customerId = c.customerId"""
        parameters = []
        if own_orders:
            sql += ' WHERE o.customerId = ?'
            parameters.append(user['id'])
        sql += ' ORDER BY o.orderId DESC OFFSET ? ROWS FETCH NEXT 26 ROWS ONLY'
        parameters.append((page - 1) * 25)
        # One extra row determines whether another bounded page exists.
        orders = cursor.execute(sql, parameters).fetchall()
        has_next = len(orders) > 25
        orders = orders[:25]

        output = ["<h1>Order List</h1>"]

        if not orders:
            output.append("<p>No orders yet</p>")

        for order_id, order_date, customer_id, first, last, total in orders:
            customer_name = f"{first or ''} {last or ''}".strip()

            output.append(
                '<table border="1">'
                "<tr><th>Order ID</th><th>Date</th><th>Customer ID</th>"
                "<th>Customer</th><th>Total</th></tr>"
                f"<tr><td>{order_id}</td>"
                f"<td>{escape_html(order_date)}</td>"
                f"<td>{escape_html(customer_id)}</td>"
                f"<td>{escape_html(customer_name)}</td>"
                f"<td>{format_currency(total)}</td></tr>"
                "</table>")

            # use the price from the order not the current product price
            sql = """
                SELECT p.productId, p.productName, op.quantity, op.price
                FROM orderproduct op
                JOIN product p ON op.productId = p.productId
                WHERE op.orderId = ?
                ORDER BY p.productId"""
            items = cursor.execute(sql, order_id).fetchall()

            output.append("<h3>Products</h3>")

            if not items:
                output.append("<p>No items</p>")
            else:
                output.append(
                    '<table border="1">'
                    "<tr><th>Product ID</th><th>Name</th><th>Quantity</th>"
                    "<th>Price</th><th>Item total</th></tr>")

                for product_id, product_name, quantity, price in items:
                    output.append(
                        f"<tr><td>{product_id}</td>"
                        f"<td>{escape_html(product_name)}</td>"
                        f"<td>{quantity}</td>"
                        f"<td>{format_currency(price)}</td>"
                        f"<td>{format_currency(quantity * price)}</td></tr>")

                output.append("</table>")

            output.append("<hr>")

        if page > 1:
            output.append(f'<p><a href="{escape_html(url_for("listorder.list_orders", page=page-1, mine=int(own_orders)))}">Previous orders</a></p>')
        if has_next:
            output.append(f'<p><a href="{escape_html(url_for("listorder.list_orders", page=page+1, mine=int(own_orders)))}">More orders</a></p>')
        return html_page("Orders", "".join(output))
    except Exception:
        # Log the actual error in the terminal; do not display credentials to users.
        current_app.logger.exception("Unable to list orders")
        return html_page("Order List Error", "<h1>Unable to retrieve orders.</h1>"), 500
    finally:
        if connection is not None:
            connection.close()
