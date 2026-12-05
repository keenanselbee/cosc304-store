"""Authenticate signed sessions against current SQL account state and permissions."""
from flask import abort, current_app, g, redirect, session, url_for
from gruk.database.connection import get_connection

AUTH_KEYS = ('customer_id', 'auth_version', 'authenticatedUser')


def clear_identity():
    for key in AUTH_KEYS:
        session.pop(key, None)


def current_user():
    if hasattr(g, 'store_user'):
        return g.store_user
    g.store_user = None
    customer_id = session.get('customer_id')
    if not isinstance(customer_id, int) or isinstance(customer_id, bool) or not 0 < customer_id <= 2147483647:
        clear_identity()
        return None
    connection = None
    try:
        connection = get_connection()
        row = connection.cursor().execute(
            'SELECT customerId, userid, isAdmin, isActive, authVersion, isGuest, characterRace FROM customer WHERE customerId=?',
            customer_id).fetchone()
    except Exception:
        current_app.logger.exception('Unable to verify account access')
        abort(503, description='Account access is temporarily unavailable. Please try again.')
    finally:
        if connection is not None:
            connection.close()
    if row is None or not row[3] or row[4] != session.get('auth_version'):
        clear_identity()
        return None
    g.store_user = {'id': row[0], 'username': row[1], 'is_admin': bool(row[2]),
                    'is_guest': bool(row[5]), 'race': row[6]}
    return g.store_user


def require_login():
    if current_user() is None:
        session['loginMessage'] = 'Please log in to access that page.'
        return redirect(url_for('login.login_page'))
    return None


def require_admin():
    response = require_login()
    if response is not None:
        return response
    if not current_user()['is_admin']:
        abort(403, description='Administrator access is required.')
    return None


def renew_session(user=None, *, preserve_entrance=False):
    # Keep the shopping visit, but rotate authentication and all form tokens.
    keys = ('productList', 'checkout_id', 'rate_visitor')
    if preserve_entrance:
        keys += ('auction_stage', 'auction_count')
    preserved = {key: session[key] for key in keys if key in session}
    session.clear()
    session.update(preserved)
    if user is not None:
        session.update(customer_id=user[0], authenticatedUser=user[1], auth_version=user[4])
        session.permanent = True
    g.pop('store_user', None)
    g.pop('auction_participant', None)
