"""Log out without deleting the Lab 7 shopping cart."""

from flask import Blueprint, redirect, url_for, request, render_template
from gruk.security.auth import renew_session, current_user
from gruk.security.config import require_csrf
from gruk.database.connection import get_connection
from gruk.presentation import html_page

bp = Blueprint("logout", __name__)


@bp.post("/logout")
def log_out():
    require_csrf()
    user = current_user()
    if user and user.get('is_guest'):
        if request.form.get('discard') != 'yes':
            return html_page('Leave this quick account?', render_template('guest-logout.html'))
        connection = get_connection()
        try:
            connection.execute('UPDATE customer SET guestKey=NULL,authVersion=authVersion+1 WHERE customerId=? AND isGuest=1', user['id'])
            connection.commit()
        finally:
            connection.close()
    renew_session()
    return redirect(url_for("index"))
