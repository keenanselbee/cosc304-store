"""Minimal customer registration; the public name is also the login username."""
from flask import Blueprint, current_app, redirect, render_template, request, url_for
from gruk.presentation import html_page
from gruk.security.auth import current_user, renew_session
from gruk.security.config import require_csrf
from gruk.security.limits import require_limit
from gruk.security.registration import RegistrationError, register_customer

bp = Blueprint('register', __name__)


@bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        require_csrf()
    if current_user():
        return redirect(url_for('index'))
    error, status = None, 200
    if request.method == 'POST':
        require_limit('register')
        try:
            row = register_customer(request.form.get('username'), request.form.get('password'))
            renew_session(row)
            return redirect(url_for('index'), code=303)
        except RegistrationError as exc:
            error, status = str(exc), 422
        except Exception:
            current_app.logger.exception('Unable to register customer')
            error, status = 'Registration is temporarily unavailable. Please try again.', 503
    return html_page('Register', render_template('register.html', error=error)), status
