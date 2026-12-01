"""Logged-in development tools with CSRF-protected mutations."""

import secrets
from flask import Blueprint, abort, current_app, redirect, request, session, url_for
from gruk.security.auth import current_user, require_login, require_admin

bp = Blueprint('lab_tools', __name__)


def tools_csrf():
    if 'tools_csrf' not in session:
        session['tools_csrf'] = secrets.token_urlsafe(32)
    return session['tools_csrf']


def require_tools_access():
    login_response = require_login()
    if login_response is not None:
        return login_response
    if request.method == 'POST':
        expected = session.get('tools_csrf', '')
        supplied = request.form.get('csrf_token', '')
        if not expected or not secrets.compare_digest(expected.encode(), supplied.encode()):
            abort(403, description='Reload the page before using Tools again.')
    return None


@bp.app_context_processor
def tools_context():
    return {'tools_csrf_token': tools_csrf() if current_user() else '',
            'allow_database_reset': current_app.config['ALLOW_DATABASE_RESET']}


def require_admin_tools_access():
    response = require_admin()
    if response is not None:
        return response
    return require_tools_access()


@bp.before_request
def protect_tools():
    return require_tools_access()


@bp.post('/tools/reset-gruk')
def reset_gruk():
    # Reset only this visitor's dialogue/entrance; preserve login, cart and mute.
    for key in ('auction_guest', 'auction_stage', 'auction_csrf'):
        session.pop(key, None)
    return redirect(url_for('index', gruk='reset'), code=303)
