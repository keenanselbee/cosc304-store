"""Small SQL-backed request limits shared by all application workers."""
import hashlib
import hmac
import math
import unicodedata

from flask import abort, current_app, jsonify, request, session
from werkzeug.exceptions import TooManyRequests
from db import get_connection


def limit_key(scope, identity):
    # Do not keep raw IPs, usernames or cookie tokens in the counter table.
    secret = current_app.config['SECRET_KEY'].encode()
    return hmac.new(secret, (scope + '\0' + identity).encode(), hashlib.sha256).hexdigest()


def consume(scope, identity, maximum, seconds=60):
    """Count one attempt atomically; return seconds to wait, or zero when allowed."""
    key = limit_key(scope, identity)
    connection = get_connection(autocommit=True)
    try:
        cursor = connection.cursor()
        # Bounded maintenance outside the counter transaction avoids lock cycles.
        cursor.execute('''DELETE TOP (100) FROM request_limit WITH (ROWLOCK, READPAST)
            WHERE expiresAt < DATEADD(day, -1, SYSUTCDATETIME())''')
        # Begin separately: ODBC prepares parameterized batches through a stored
        # procedure, which must not change the transaction nesting count.
        cursor.execute('SET XACT_ABORT ON; BEGIN TRANSACTION')
        cursor.execute('''DECLARE @result int;
            EXEC @result=sys.sp_getapplock @Resource=?, @LockMode='Exclusive',
                @LockOwner='Transaction', @LockTimeout=3000;
            IF @result < 0 THROW 51000, 'Request counter lock unavailable', 1;''', 'gruk-limit-' + key)
        now = cursor.execute('SELECT SYSUTCDATETIME()').fetchone()[0]
        row = cursor.execute('SELECT hits, expiresAt FROM request_limit WHERE limitKey=?', key).fetchone()
        retry = 0
        if row is None:
            cursor.execute('INSERT INTO request_limit(limitKey,hits,expiresAt) VALUES (?,1,DATEADD(second,?,?))',
                           [key, seconds, now])
        elif row[1] <= now:
            cursor.execute('UPDATE request_limit SET hits=1,expiresAt=DATEADD(second,?,?) WHERE limitKey=?',
                           [seconds, now, key])
        elif row[0] >= maximum:
            retry = max(1, math.ceil((row[1] - now).total_seconds()))
        else:
            cursor.execute('UPDATE request_limit SET hits=hits+1 WHERE limitKey=?', key)
        cursor.execute('COMMIT TRANSACTION')
        return retry
    except Exception:
        connection.cursor().execute('IF @@TRANCOUNT>0 ROLLBACK TRANSACTION')
        raise
    finally:
        connection.close()


def require_limit(action, *, identity=None):
    if not current_app.config['RATE_LIMIT_ENABLED']:
        return
    # Per-network ceilings allow a class behind one public IP. Smaller identity
    # limits stop one visitor monopolizing the demo; rejected requests still count.
    individual, network = {'login': (10, 120), 'order': (10, 300),
                           'entry': (60, 600), 'cart': (120, 1200)}[action]
    if action == 'login':
        identity = unicodedata.normalize('NFKC', identity or '').casefold()[:128]
    elif identity is None:
        identity = str(session.get('customer_id') or session.get('auction_csrf') or session.get('csrf_token', ''))
    try:
        retry = consume(action + '-network', request.remote_addr or 'unknown', network)
        if not retry:
            retry = consume(action + '-visitor', identity, individual)
    except Exception:
        current_app.logger.exception('Request limits unavailable')
        abort(503, description='This action is temporarily unavailable. Please try again.')
    if retry:
        message = 'Too many attempts. Wait a minute and try again.'
        if request.is_json:
            response = jsonify(error=message)
            response.status_code = 429
            response.headers['Retry-After'] = str(retry)
            abort(response)
        raise TooManyRequests(description=message, retry_after=retry)
