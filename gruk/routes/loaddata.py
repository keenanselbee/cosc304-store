"""Check database status and optionally restore the initial store data."""

from flask import Blueprint, abort, current_app
from gruk.database.connection import get_connection, close_connection
from gruk.presentation import html_page
from gruk.database.setup import setup_database
from gruk.routes.lab_tools import require_admin_tools_access, tools_csrf

bp = Blueprint("loaddata", __name__)
@bp.before_request
def protect_database_tools():
    response = require_admin_tools_access()
    if response is not None:
        return response
    if not current_app.config['ALLOW_DATABASE_RESET']:
        abort(404)


def get_counts():
    connection = get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute("""SELECT
            (SELECT COUNT(*) FROM customer) AS customers,
            (SELECT COUNT(*) FROM product) AS products,
            (SELECT COUNT(*) FROM ordersummary) AS orders""")
        return cursor.fetchone()
    finally:
        close_connection(connection, cursor)


def render_status(message="", counts=None):
    if counts is None:
        summary = ("<p>Unable to access the store database. "
                   "Check Docker and SQL Server logs.</p>")
    else:
        summary = ("<h3>Database connection successful.</h3>"
                   f"<p>Customers: {counts[0]}</p><p>Products: {counts[1]}</p>"
                   f"<p>Orders: {counts[2]}</p>")
    return html_page("COSC 304 Database Setup", f"""
        <h2>COSC 304 Store Database</h2>{message}{summary}<hr>
        <h3>Reset Database</h3>
        <p>Resetting deletes orders, customers, products, and other changes,
        and restores the sample data with Gruk's themed catalogue and orders.</p>
        <form method="post" action="/loaddata"
          data-confirm="Reset database and delete existing data?">
          <input type="hidden" name="csrf_token" value="{tools_csrf()}">
          <input class="button button-warning" type="submit" value="Reset Database"></form>
        <p><a href="/">Back to Shop</a></p>""")


@bp.get("/loaddata")
def check_database():
    try:
        return render_status(counts=get_counts())
    except Exception:
        current_app.logger.exception("Store database check failed")
        return render_status(), 503


@bp.post("/loaddata")
def reset_database():
    try:
        setup_database(reset=True)
        return render_status("<p><strong>Database reset completed successfully.</strong></p>",
                             get_counts())
    except Exception:
        current_app.logger.exception("Store database reset failed")
        return render_status("<p><strong>Database reset failed.</strong> "
                             "Check server logs. No partial reset was saved.</p>"), 500
