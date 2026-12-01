"""Log out without deleting the Lab 7 shopping cart."""

from flask import Blueprint, redirect, url_for
from routes.auth import renew_session
from security import require_csrf

bp = Blueprint("logout", __name__)


@bp.post("/logout")
def log_out():
    require_csrf()
    renew_session()
    return redirect(url_for("index"))
