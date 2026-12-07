"""Optional disposable-stack WSGI timing, never loaded by the production command.

Mount this directory on PYTHONPATH and use auction_burst_timing:app instead of
app:app. Refuse non-rehearsal images. Headers contain durations only, never SQL,
parameters, credentials or customer identities. Driver operations are delegated
unchanged; timings include waits, not just database CPU.
"""
from contextvars import ContextVar
from functools import wraps
from pathlib import Path
import json
import os
import re
from time import perf_counter

identity = Path('/app/static/rehearsal-identity.txt')
if not identity.is_file() or not re.fullmatch(r'gruk-auction-check-[a-f0-9]{12}', identity.read_text().strip()):
    raise RuntimeError('Burst timing requires a disposable rehearsal identity')

measurements = ContextVar('burst_measurements', default=None)


def timed(name, call, *args, **kwargs):
    values = measurements.get()
    if values is None:
        return call(*args, **kwargs)
    start = perf_counter()
    try:
        return call(*args, **kwargs)
    finally:
        values[name] = values.get(name, 0) + (perf_counter() - start) * 1000


class Cursor:
    def __init__(self, cursor):
        self._cursor = cursor

    def __getattr__(self, name):
        value = getattr(self._cursor, name)
        if name in ('fetchone', 'fetchall', 'fetchmany', 'nextset', 'close'):
            return lambda *args, **kwargs: timed('sql', value, *args, **kwargs)
        return value

    def execute(self, sql, *args, **kwargs):
        if 'SET XACT_ABORT ON; SET LOCK_TIMEOUT' in sql and 'auction_room' in sql:
            timed('room_lock', timed, 'sql', self._cursor.execute, sql, *args, **kwargs)
        else:
            timed('sql', self._cursor.execute, sql, *args, **kwargs)
        return self

    def __iter__(self):
        return self

    def __next__(self):
        return timed('sql', next, self._cursor)


class Connection:
    def __init__(self, connection):
        self._connection = connection

    def __getattr__(self, name):
        value = getattr(self._connection, name)
        if name in ('commit', 'rollback', 'close'):
            return lambda *args, **kwargs: timed('sql', value, *args, **kwargs)
        return value

    def cursor(self):
        return Cursor(self._connection.cursor())


from gruk.database import connection as database
original_connection = database.get_connection


@wraps(original_connection)
def get_connection(*args, **kwargs):
    return Connection(timed('checkout', original_connection, *args, **kwargs))


database.get_connection = get_connection
from app import app
from gruk.routes import auction, auction_live
from gruk.security import passwords


def wrap_stage(name, call):
    @wraps(call)
    def wrapped(*args, **kwargs):
        return timed(name, call, *args, **kwargs)
    return wrapped


auction_live.limit = wrap_stage('limits', auction_live.limit)
auction_live.access = wrap_stage('auth', auction_live.access)
auction.require_limit = wrap_stage('limits', auction.require_limit)
auction.register_guest = wrap_stage('guest_signup', auction.register_guest)
auction.join_event = wrap_stage('join_event', auction.join_event)


class HashSlots:
    """Observe the existing semaphore without changing its capacity or order."""
    def __init__(self, slots):
        self._slots = slots

    def __enter__(self):
        return timed('hash_wait', self._slots.__enter__)

    def __exit__(self, *args):
        return self._slots.__exit__(*args)


class Hasher:
    def __init__(self, hasher):
        self._hasher = hasher

    def __getattr__(self, name):
        value = getattr(self._hasher, name)
        return wrap_stage('hash_work', value) if name in ('hash', 'verify') else value


passwords._hash_slots = HashSlots(passwords._hash_slots)
passwords._hasher = Hasher(passwords._hasher)
original_wsgi = app.wsgi_app


def diagnostic_wsgi(environ, start_response):
    values = {}
    token = measurements.set(values)
    start = perf_counter()

    def respond(status, headers, exc_info=None):
        values['app'] = (perf_counter() - start) * 1000
        # Retain completion timings even if a browser already hit its deadline.
        # No request bodies, names, cookies, tokens, SQL or passwords are logged.
        if 'guest_signup' in values:
            print('signup-timing ' + json.dumps(dict(worker=os.getpid(), status=status.split()[0],
                  durations={name: round(value, 3) for name, value in values.items()})), flush=True)
        headers.append(('Server-Timing', ', '.join(f'{name};dur={duration:.3f}' for name, duration in values.items())))
        return start_response(status, headers, exc_info)

    try:
        return original_wsgi(environ, respond)
    finally:
        measurements.reset(token)


app.wsgi_app = diagnostic_wsgi
