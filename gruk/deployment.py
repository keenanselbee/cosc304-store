"""Explicit production setup, startup checks and the internal health probe."""
import argparse
import os
import urllib.request

from gruk.database.setup import database_name, setup_database, VERSION
from gruk.database.connection import get_connection
from gruk.security.passwords import verify_password
from gruk.database.accounts import gruk_password, prepare_account


def secret(name, minimum=24):
    value = os.getenv(name, '')
    if len(value) < minimum or value.lower().startswith(('replace', 'change', 'example')):
        raise ValueError(f'Set a private {name} with at least {minimum} characters')
    return value


def prepare_demo_accounts(cursor, admin_password):
    """Provision private Gruk and shared regular Grog in the setup transaction."""
    account_ids = []
    for username, password, administrator in (('gruk', admin_password, True), ('grog', 'ale', False)):
        account_ids.append(prepare_account(cursor, username, password, administrator))
    # Preserve both demo identities but disable unused samples and extra admins.
    cursor.execute('''UPDATE customer SET isActive=0,authVersion=authVersion+1
        WHERE customerId NOT IN (?,?) AND isActive=1 AND (customerId<=5 OR isAdmin=1)''', account_ids)


def prepare_production():
    if os.getenv('APP_ENV') != 'production':
        raise ValueError('Production setup requires APP_ENV=production')
    secret('DB_PASSWORD')
    app_password = secret('DB_APP_PASSWORD')
    admin_password = gruk_password()
    name = database_name()
    setup_database(name)
    connection = get_connection('master', autocommit=True)
    try:
        cursor = connection.cursor()
        # SQL password DDL does not accept bound parameters. Escape the literal;
        # login/user identifiers are fixed, never supplied by a browser.
        literal = "N'" + app_password.replace("'", "''") + "'"
        exists = cursor.execute("SELECT name FROM sys.sql_logins WHERE name='gruk_app'").fetchone()
        verb = 'ALTER' if exists else 'CREATE'
        cursor.execute(f'{verb} LOGIN [gruk_app] WITH PASSWORD={literal}, CHECK_POLICY=ON')
    finally:
        connection.close()
    connection = get_connection(name)
    try:
        cursor = connection.cursor()
        prepare_demo_accounts(cursor, admin_password)
        cursor.execute("IF USER_ID('gruk_app') IS NULL CREATE USER [gruk_app] FOR LOGIN [gruk_app]")
        cursor.execute('GRANT SELECT ON SCHEMA::dbo TO [gruk_app]')
        for table in ('ordersummary', 'orderproduct', 'shipment'):
            cursor.execute(f'GRANT INSERT ON dbo.{table} TO [gruk_app]')
        for table, column in (('customer', 'password'), ('ordersummary', 'totalAmount'), ('productinventory', 'quantity')):
            cursor.execute(f'GRANT UPDATE ON dbo.{table} ({column}) TO [gruk_app]')
        cursor.execute('GRANT INSERT,UPDATE,DELETE ON dbo.request_limit TO [gruk_app]')
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    print('Production database prepared; private Gruk and public Grog enabled, unused sample users disabled.')


def check_production():
    if os.getenv('APP_ENV') != 'production' or os.getenv('DB_USER') != 'gruk_app':
        raise ValueError('Use production mode and the restricted gruk_app database login')
    secret('DB_PASSWORD')
    secret('FLASK_SECRET_KEY', 32)
    from flask import Flask
    from gruk.security.config import configure_security
    configure_security(Flask('production-check'))
    connection = get_connection()
    try:
        cursor = connection.cursor()
        if cursor.execute('SELECT MAX(version) FROM schema_version').fetchone()[0] != VERSION:
            raise ValueError('Run the production setup command for this app version')
        rights = cursor.execute("SELECT IS_SRVROLEMEMBER('sysadmin'),IS_MEMBER('db_owner')").fetchone()
        if any(rights):
            raise ValueError('The application database login must not own the database or server')
        admins = list(cursor.execute('SELECT userid,password FROM customer WHERE isAdmin=1 AND isActive=1'))
        if len(admins) != 1 or admins[0][0] != 'gruk' or verify_password(admins[0][1], 'axe'):
            raise ValueError('Run production setup to configure a private Gruk administrator')
        grog = list(cursor.execute("SELECT password,isAdmin,isActive FROM customer WHERE userid='grog'"))
        if len(grog) != 1 or grog[0][1] or not grog[0][2] or not verify_password(grog[0][0], 'ale'):
            raise ValueError('Run production setup to enable grog / ale as a regular customer')
        if cursor.execute("""SELECT customerId FROM customer WHERE customerId<=5 AND isActive=1
            AND userid NOT IN ('gruk','grog')""").fetchone():
            raise ValueError('Run production setup to disable unused sample logins')
    finally:
        connection.close()
    print('Production startup checks passed.')


def health():
    host = os.environ['TRUSTED_HOSTS'].split(',')[0].strip()
    # The catalogue exercises SQL as well as HTTP; a login form alone can hide a DB outage.
    req = urllib.request.Request('http://127.0.0.1:5000/', headers={
        'Host': host, 'CF-Connecting-IP': '127.0.0.1', 'X-Forwarded-Proto': 'https'})
    with urllib.request.urlopen(req, timeout=5) as response:
        if response.status != 200:
            raise RuntimeError('App health check failed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('setup', 'check', 'health'))
    action = parser.parse_args().action
    {'setup': prepare_production, 'check': check_production, 'health': health}[action]()
