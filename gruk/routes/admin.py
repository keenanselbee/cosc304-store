"""Daily sales totals for the administrator report."""

from flask import Blueprint, current_app
from gruk.database.connection import get_connection
from gruk.presentation import escape_html, format_currency, html_page
from gruk.security.auth import require_admin

bp = Blueprint("admin", __name__)


@bp.get("/admin")
def admin_report():
    # --------------------------------
    redirect_response = require_admin()
    if redirect_response is not None:
        return redirect_response

    connection = None
    cursor = None
    navigation = '<p><a href="/">Back to Shop</a></p>'
    try:
        connection = get_connection()
        cursor = connection.cursor()
        query = """SELECT CAST(orderDate AS date), SUM(totalAmount)
                   FROM ordersummary
                   GROUP BY CAST(orderDate AS date)
                   ORDER BY CAST(orderDate AS date)"""
        cursor.execute(query)

        rows = []
        # turn each result into a row
        for row in cursor:
            sales_date, total = row
            rows.append(f"<tr><td>{escape_html(sales_date)}</td>"
                        f"<td>{format_currency(total)}</td></tr>")

        output = "<h1>Daily Sales Report</h1>"
        if rows:
            output += ('<table border="1"><tr><th>Date</th><th>Total sales</th></tr>'
                       + "".join(rows) + "</table>")
        else:
            output += "<p>No sales found</p>"
        return html_page("Administrator Report", output + navigation)
    except Exception:
        current_app.logger.exception("Unable to load sales report")
        return html_page("Administrator Report",
                         "<p>Unable to load sales report</p>" + navigation), 500
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
    # --------------------------------
