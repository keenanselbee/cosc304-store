"""Explicit production setup, startup checks and the internal health probe."""
import argparse
import os
import urllib.request

from gruk.database.setup import database_name, setup_database, VERSION
from gruk.database.connection import get_connection, close_connection
from gruk.security.passwords import verify_password
from gruk.database.accounts import gruk_password, prepare_account
from gruk.auction.permissions import grant_web, grant_scheduler, grant_renderer


def secret(name, minimum=24):
    value = os.getenv(name, '')
    if len(value) < minimum or value.lower().startswith(('replace', 'change', 'example')):
        raise ValueError(f'Set a private {name} with at least {minimum} characters')
    return value


def prepare_demo_accounts(cursor, admin_password):
    """Provision private Gruk; preserve but disable historical sample logins."""
    admin_id = prepare_account(cursor, 'gruk', admin_password, True)
    cursor.execute('''UPDATE customer SET isActive=0,isAdmin=0,authVersion=authVersion+1
        WHERE customerId<>? AND (isActive=1 OR isAdmin=1)
        AND (customerId<=5 OR isAdmin=1 OR userid='grog')''', admin_id)


def grant_runtime_permissions(cursor):
    cursor.execute('GRANT SELECT ON SCHEMA::dbo TO [gruk_app]')
    for table in ('ordersummary', 'orderproduct', 'shipment', 'customer', 'auction_participant'):
        cursor.execute(f'GRANT INSERT ON dbo.{table} TO [gruk_app]')
    for table, column in (('customer', 'password'), ('ordersummary', 'totalAmount'), ('productinventory', 'quantity')):
        cursor.execute(f'GRANT UPDATE ON dbo.{table} ({column}) TO [gruk_app]')
    cursor.execute('GRANT INSERT,UPDATE,DELETE ON dbo.request_limit TO [gruk_app]')
    cursor.execute('GRANT UPDATE ON dbo.customer (address,city,state,postalCode,country,password,isGuest,guestKey,authVersion) TO [gruk_app]')
    grant_web(cursor)


def prepare_production():
    if os.getenv('APP_ENV') != 'production':
        raise ValueError('Production setup requires APP_ENV=production')
    secret('DB_PASSWORD')
    app_password = secret('DB_APP_PASSWORD')
    auction = os.getenv('AUCTION_BACKEND', 'showcase') == 'sql'
    scheduler_password = secret('DB_SCHEDULER_PASSWORD') if auction else None
    renderer_password = secret('DB_RENDERER_PASSWORD') if auction else None
    admin_password = gruk_password()
    name = database_name()
    setup_database(name)
    connection = get_connection('master', autocommit=True)
    cursor = None
    try:
        cursor = connection.cursor()
        # SQL password DDL does not accept bound parameters. Escape the literal;
        # login/user identifiers are fixed, never supplied by a browser.
        accounts = [('gruk_app', app_password)]
        if auction:
            accounts.append(('gruk_scheduler', scheduler_password))
            accounts.append(('gruk_renderer', renderer_password))
        for account, password in accounts:
            literal = "N'" + password.replace("'", "''") + "'"
            exists = cursor.execute('SELECT name FROM sys.sql_logins WHERE name=?', account).fetchone()
            verb = 'ALTER' if exists else 'CREATE'
            cursor.execute(f'{verb} LOGIN [{account}] WITH PASSWORD={literal}, CHECK_POLICY=ON')
    finally:
        close_connection(connection, cursor)
    connection = get_connection(name)
    cursor = None
    try:
        cursor = connection.cursor()
        prepare_demo_accounts(cursor, admin_password)
        cursor.execute("IF USER_ID('gruk_app') IS NULL CREATE USER [gruk_app] FOR LOGIN [gruk_app]")
        grant_runtime_permissions(cursor)
        if auction:
            cursor.execute("IF USER_ID('gruk_scheduler') IS NULL CREATE USER [gruk_scheduler] FOR LOGIN [gruk_scheduler]")
            grant_scheduler(cursor)
            cursor.execute("IF USER_ID('gruk_renderer') IS NULL CREATE USER [gruk_renderer] FOR LOGIN [gruk_renderer]")
            grant_renderer(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        close_connection(connection, cursor)
    print('Production database prepared; private Gruk enabled, sample logins disabled, registration available.')


def check_production(*, scheduler=False, renderer=False):
    expected_user = 'gruk_renderer' if renderer else 'gruk_scheduler' if scheduler else 'gruk_app'
    if os.getenv('APP_ENV') != 'production' or os.getenv('DB_USER') != expected_user:
        raise ValueError(f'Use production mode and the restricted {expected_user} database login')
    secret('DB_PASSWORD')
    if not scheduler and not renderer:
        secret('FLASK_SECRET_KEY', 32)
        from flask import Flask
        from gruk.security.config import configure_security
        configure_security(Flask('production-check'))
    connection = get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        if cursor.execute('SELECT MAX(version) FROM schema_version').fetchone()[0] != VERSION:
            raise ValueError('Run the production setup command for this app version')
        rights = cursor.execute("SELECT IS_SRVROLEMEMBER('sysadmin'),IS_MEMBER('db_owner')").fetchone()
        if any(rights):
            raise ValueError('The application database login must not own the database or server')
        if renderer:
            if os.getenv('AUCTION_BACKEND') != 'sql':
                raise ValueError('The renderer requires the SQL auction backend')
            rights = cursor.execute("""SELECT HAS_PERMS_BY_NAME('dbo.auction_deed_render','OBJECT','UPDATE'),
                HAS_PERMS_BY_NAME('dbo.customer','OBJECT','SELECT','password','COLUMN'),
                HAS_PERMS_BY_NAME('dbo.auction_award','OBJECT','UPDATE'),
                HAS_PERMS_BY_NAME('dbo.auction_participant','OBJECT','UPDATE')""").fetchone()
            if rights[0] != 1 or any(rights[1:]):
                raise ValueError('Renderer SQL grants are missing or too broad')
            return
        if scheduler:
            if os.getenv('AUCTION_BACKEND') != 'sql':
                raise ValueError('The scheduler requires the SQL auction backend')
            rights = cursor.execute("""SELECT HAS_PERMS_BY_NAME('dbo.auction_scheduler_state','OBJECT','UPDATE'),
                HAS_PERMS_BY_NAME('dbo.customer','OBJECT','SELECT','password','COLUMN'),
                HAS_PERMS_BY_NAME('dbo.customer','OBJECT','UPDATE')""").fetchone()
            if rights[0] != 1 or rights[1] or rights[2]:
                raise ValueError('Scheduler SQL grants are missing or too broad')
            return
        admins = list(cursor.execute('SELECT userid,password FROM customer WHERE isAdmin=1 AND isActive=1'))
        if len(admins) != 1 or admins[0][0] != 'gruk' or verify_password(admins[0][1], 'axe'):
            raise ValueError('Run production setup to configure a private Gruk administrator')
        grog = list(cursor.execute("SELECT password,isAdmin,isActive FROM customer WHERE userid='grog'"))
        if any(row[1] or row[2] for row in grog):
            raise ValueError('Run production setup to disable the shared Grog login')
        if cursor.execute("""SELECT customerId FROM customer WHERE customerId<=5 AND isActive=1
            AND userid NOT IN ('gruk','grog')""").fetchone():
            raise ValueError('Run production setup to disable unused sample logins')
        if os.getenv('AUCTION_BACKEND') == 'sql':
            allowed = cursor.execute("""SELECT HAS_PERMS_BY_NAME('dbo.auction_bid','OBJECT','INSERT'),
                HAS_PERMS_BY_NAME('dbo.auction_presence','OBJECT','UPDATE','expiresAt','COLUMN'),
                HAS_PERMS_BY_NAME('dbo.auction_presence','OBJECT','UPDATE','tabId','COLUMN'),
                HAS_PERMS_BY_NAME('dbo.auction_scheduler_state','OBJECT','UPDATE'),
                HAS_PERMS_BY_NAME('dbo.customer','OBJECT','UPDATE','isAdmin','COLUMN')""").fetchone()
            if allowed[0] != 1 or allowed[1] != 1 or any(allowed[2:]):
                raise ValueError('Auction web SQL grants are missing or too broad')
    finally:
        close_connection(connection, cursor)
    print('Production startup checks passed.')


def health():
    host = os.environ['TRUSTED_HOSTS'].split(',')[0].strip()
    # The catalogue exercises SQL as well as HTTP; a login form alone can hide a DB outage.
    req = urllib.request.Request('http://127.0.0.1:5000/', headers={
        'Host': host, 'CF-Connecting-IP': '127.0.0.1', 'X-Forwarded-Proto': 'https'})
    with urllib.request.urlopen(req, timeout=5) as response:
        if response.status != 200:
            raise RuntimeError('App health check failed')
    if os.getenv('AUCTION_BACKEND') == 'sql':
        from gruk.auction.health import require_healthy
        require_healthy()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('setup', 'check', 'health'))
    action = parser.parse_args().action
    {'setup': prepare_production, 'check': check_production, 'health': health}[action]()
