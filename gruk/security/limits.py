"""Cheap per-worker burst guard and SQL-backed action limits shared across workers."""
import hashlib
import hmac
import math
import secrets
from collections import OrderedDict
from threading import Lock
from time import monotonic

from flask import abort, current_app, jsonify, request, session
from werkzeug.exceptions import TooManyRequests
from gruk.database.connection import get_connection


def visitor_id():
    # Signed browser identity, independent of a shared login and rotated CSRF tokens.
    if 'rate_visitor' not in session:
        session['rate_visitor'] = secrets.token_urlsafe(24)
    return session['rate_visitor']


def reject_limit(retry):
    message = 'Too many attempts. Wait a moment and try again.'
    if request.is_json or request.blueprint == 'auction_live':
        response = jsonify(error=message)
        response.status_code = 429
        response.headers['Retry-After'] = str(retry)
        abort(response)
    raise TooManyRequests(description=message, retry_after=retry)


class BurstGuard:
    """Bounded, thread-safe per-worker guard; rejected bursts never reach SQL."""
    def __init__(self):
        self.buckets = OrderedDict()
        self.lock = Lock()

    def consume(self, visitor, network):
        now = monotonic()
        limits = ((('visitor', visitor), 30), (('network', network), 600))
        with self.lock:
            updates = []
            for key, maximum in limits:
                hits, expires = self.buckets.get(key, (0, now + 10))
                if expires <= now:
                    hits, expires = 0, now + 10
                if hits >= maximum:
                    return max(1, math.ceil(expires - now))
                updates.append((key, (hits + 1, expires)))
            for key, value in updates:
                self.buckets[key] = value
                self.buckets.move_to_end(key)
            while len(self.buckets) > 4096:
                self.buckets.popitem(last=False)
        return 0


def configure_request_limits(app):
    app.extensions['burst_guard'] = BurstGuard()

    @app.before_request
    def guard_dynamic_requests():
        # Exclude static assets and unmatched URLs; cover reads, HEAD and mutations
        # before authentication queries, product queries or password hashing.
        if app.config['RATE_LIMIT_ENABLED'] and request.endpoint and request.endpoint != 'static':
            retry = app.extensions['burst_guard'].consume(visitor_id(), request.remote_addr or 'unknown')
            if retry:
                reject_limit(retry)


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


def require_limit(action):
    if not current_app.config['RATE_LIMIT_ENABLED']:
        return
    # Check the browser first: repeatedly rejected attempts must not drain the
    # classroom's network allowance. No username/account-wide lockout.
    individual, network = {'login': (10, 120), 'register': (5, 120), 'order': (10, 300),
                           'entry': (60, 600), 'cart': (120, 1200)}[action]
    try:
        retry = consume(action + '-visitor', visitor_id(), individual)
        if not retry:
            retry = consume(action + '-network', request.remote_addr or 'unknown', network)
    except Exception:
        current_app.logger.exception('Request limits unavailable')
        abort(503, description='This action is temporarily unavailable. Please try again.')
    if retry:
        reject_limit(retry)
