"""Login form (provided for Lab 8)."""

from flask import Blueprint, session, url_for
from gruk.presentation import escape_html, html_page
from gruk.security.config import csrf_field

bp = Blueprint("login", __name__)


@bp.get("/login")
def login_page():
    message = session.pop("loginMessage", None)
    notice = f"<p>{escape_html(message)}</p>" if message else ""
    return html_page("Log In", f"""
        <h1>Log In</h1>
        {notice}
        <form method="post" action="{url_for('validate_login.validate_login')}">
          {csrf_field()}
          <p><label>User ID:
             <input name="username" type="text" maxlength="24" autocomplete="username" required>
          </label></p>
          <p><label>Password:
             <input name="password" type="password" maxlength="128" autocomplete="current-password" required>
          </label></p>
          <p><button type="submit">Log In</button></p>
        </form>
        <p>New here? <a href="{url_for('register.register')}">Create an account</a></p>
        <p><a href="/">Back to Shop</a></p>
    """)
