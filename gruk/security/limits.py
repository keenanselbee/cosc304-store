"""Cheap per-worker burst guard and SQL-backed action limits shared across workers."""
import hashlib
import hmac
import math
import secrets
from collections import OrderedDict
from threading import BoundedSemaphore, Lock
from time import monotonic

from flask import abort, current_app, jsonify, request, session
from werkzeug.exceptions import TooManyRequests
from gruk.database.connection import get_connection, close_connection


# Two production workers admit at most eight counter batches to SQL. Queue
# briefly before opening a connection, rather than filling SQL with requests
# waiting on the same classroom counter. The database still owns every limit.
_counter_slots = BoundedSemaphore(4)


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

    def consume(self, visitor, network, *, classroom=False, state_poll=False):
        now = monotonic()
        kind = 'state' if state_poll else 'dynamic'
        individual, shared = (20, 2000) if state_poll else (30, 1200 if classroom else 600)
        limits = (((kind, 'visitor', visitor), individual), ((kind, 'network', network), shared))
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
            classroom = app.config.get('AUCTION_BACKEND') == 'sql'
            retry = app.extensions['burst_guard'].consume(visitor_id(), request.remote_addr or 'unknown',
                classroom=classroom, state_poll=classroom and request.endpoint == 'auction_live.state')
            if retry:
                reject_limit(retry)


def limit_key(scope, identity):
    # Do not keep raw IPs, usernames or cookie tokens in the counter table.
    secret = current_app.config['SECRET_KEY'].encode()
    return hmac.new(secret, (scope + '\0' + identity).encode(), hashlib.sha256).hexdigest()


def consume(scope, identity, maximum, seconds=60):
    """Count one attempt atomically; return seconds to wait, or zero when allowed."""
    return consume_limits([(scope, identity, maximum)], seconds)


def consume_limits(limits, seconds=60):
    """Check ordered counters in one short transaction; stop at the first denial."""
    keys = [(limit_key(scope, identity), maximum) for scope, identity, maximum in limits]
    if not keys:
        return 0
    if not _counter_slots.acquire(timeout=3):
        raise TimeoutError('Request counter admission unavailable')
    connection = cursor = None
    try:
        connection = get_connection(autocommit=True)
        cursor = connection.cursor()
        # Keep the complete ordered pair in one batch. In particular, release
        # the classroom network lock without waiting for another driver trip.
        # Browser denial still stops before touching the shared network counter.
        # Repeat parameterized statements for the ordered counters rather than
        # allocating a temporary SQL table for every presence/image request.
        counter = '''IF @retry=0
              BEGIN
                SET @key=?; SET @maximum=?;
                SET @resource='gruk-limit-'+@key;
                SET @hits=NULL; SET @expires=NULL;
                EXEC @result=sys.sp_getapplock @Resource=@resource, @LockMode='Exclusive',
                    @LockOwner='Transaction', @LockTimeout=3000;
                IF @result < 0 THROW 51000, 'Request counter lock unavailable', 1;
                SET @now=SYSUTCDATETIME();
                SELECT @hits=hits,@expires=expiresAt FROM request_limit WHERE limitKey=@key;
                IF @hits IS NULL
                    INSERT INTO request_limit(limitKey,hits,expiresAt)
                        VALUES (@key,1,DATEADD(second,@seconds,@now));
                ELSE IF @expires<=@now
                    UPDATE request_limit SET hits=1,expiresAt=DATEADD(second,@seconds,@now) WHERE limitKey=@key;
                ELSE IF @hits>=@maximum
                BEGIN
                    SET @retry=CEILING(DATEDIFF_BIG(millisecond,@now,@expires)/1000.0);
                    IF @retry<1 SET @retry=1;
                END
                ELSE
                    UPDATE request_limit SET hits=hits+1 WHERE limitKey=@key;
              END;'''
        parameters = [value for key, maximum in keys for value in (key, maximum)]
        return cursor.execute(f'''SET NOCOUNT ON; SET XACT_ABORT ON;
            DELETE TOP (100) FROM request_limit WITH (ROWLOCK, READPAST)
                WHERE expiresAt < DATEADD(day, -1, SYSUTCDATETIME());
            DECLARE @result int,@key char(64),@maximum int,@seconds int=?,
                @resource varchar(75),@now datetime2,@hits int,@expires datetime2,@retry int=0;
            BEGIN TRY
              BEGIN TRANSACTION;
              {counter * len(keys)}
              COMMIT TRANSACTION;
            END TRY
            BEGIN CATCH
              IF @@TRANCOUNT>0 ROLLBACK TRANSACTION;
              THROW;
            END CATCH;
            SELECT @retry;''', seconds, *parameters).fetchone()[0]
    finally:
        try:
            close_connection(connection, cursor)
        finally:
            _counter_slots.release()


def require_limit(action):
    if not current_app.config['RATE_LIMIT_ENABLED']:
        return
    # Check the browser first: repeatedly rejected attempts must not drain the
    # classroom's network allowance. No username/account-wide lockout.
    individual, network = {'login': (10, 120), 'register': (5, 120), 'order': (10, 300),
                           'entry': (60, 600), 'cart': (120, 1200),
                           'auction_bid': (30, 4000), 'auction_presence': (240, 24000),
                           'auction_admin': (60, 600), 'auction_deed': (12, 1200),
                           'auction_deed_preview': (60, 6000),
                           'auction_demo_status': (30, 6000), 'auction_demo_queue': (6, 600)}[action]
    if current_app.config.get('AUCTION_BACKEND') == 'sql' and action in ('login', 'register'):
        network = 300
    try:
        retry = consume_limits([(action + '-visitor', visitor_id(), individual),
                                (action + '-network', request.remote_addr or 'unknown', network)])
    except Exception:
        current_app.logger.exception('Request limits unavailable')
        abort(503, description='This action is temporarily unavailable. Please try again.')
    if retry:
        reject_limit(retry)
