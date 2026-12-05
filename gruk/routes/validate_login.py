"""Verify password hashes and renew the signed login session."""
from flask import Blueprint, current_app, redirect, request, session, url_for
from gruk.security.passwords import hash_password, verify_password, needs_rehash
from gruk.database.connection import get_connection, close_connection
from gruk.security.auth import renew_session
from gruk.security.config import require_csrf
from gruk.security.limits import require_limit

bp = Blueprint('validate_login', __name__)
_DUMMY_HASH = hash_password('not-a-real-account')


def authenticate(username, password):
    username = username.strip() if isinstance(username, str) else ''
    password = password if isinstance(password, str) else ''
    row = None
    connection = None
    cursor = None
    try:
        if 1 <= len(username) <= 24 and 1 <= len(password) <= 128:
            connection = get_connection()
            rows = connection.cursor().execute(
                'SELECT customerId, userid, password, isActive, authVersion FROM customer WHERE userid=? AND isGuest=0', username).fetchall()
            # Reject ambiguous legacy usernames rather than choosing an arbitrary account.
            row = rows[0] if len(rows) == 1 else None
        valid = verify_password(row[2] if row else _DUMMY_HASH, password[:128])
        if valid and row and row[3] and needs_rehash(row[2]):
            # Do not overwrite a password changed or account revoked during login.
            cursor = connection.cursor().execute(
                'UPDATE customer SET password=? WHERE customerId=? AND password=? '
                'AND isActive=1 AND authVersion=?',
                [hash_password(password), row[0], row[2], row[4]])
            valid = cursor.rowcount == 1
            connection.commit()
    finally:
        close_connection(connection, cursor)
    return row if valid and row and row[3] else None


@bp.post('/validateLogin')
def validate_login():
    require_csrf()
    require_limit('login')
    try:
        row = authenticate(request.form.get('username'), request.form.get('password'))
    except Exception:
        current_app.logger.exception('Unable to check login')
        renew_session()
        return 'Login is temporarily unavailable. Please try again.', 503
    if row:
        renew_session(row)
        return redirect(url_for('index'))
    renew_session()
    session['loginMessage'] = 'Invalid username or password.'
    return redirect(url_for('login.login_page'))
