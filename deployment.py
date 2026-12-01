"""Explicit production setup, startup checks and the internal health probe."""
import argparse
import os
import urllib.request

from database_setup import database_name, setup_database, VERSION
from db import get_connection
from passwords import hash_password, verify_password


def secret(name, minimum=24):
    value = os.getenv(name, '')
    if len(value) < minimum or value.lower().startswith(('replace', 'change', 'example')):
        raise ValueError(f'Set a private {name} with at least {minimum} characters')
    return value


def prepare_demo_accounts(cursor, admin_password):
    """Provision private Gruk and shared regular Grog in the setup transaction."""
    account_ids = []
    for username, password, administrator in (('gruk', admin_password, True), ('grog', 'ale', False)):
        rows = list(cursor.execute(
            'SELECT customerId,password,isAdmin,isActive FROM customer WHERE userid=?', username))
        if len(rows) != 1:
            raise ValueError(f'Expected one {username} account; no account changes saved')
        customer_id, stored, admin, active = rows[0]
        account_ids.append(customer_id)
        if admin != administrator or not active or not verify_password(stored, password):
            cursor.execute('''UPDATE customer SET password=?,isAdmin=?,isActive=1,
                authVersion=authVersion+1 WHERE customerId=?''',
                [hash_password(password), administrator, customer_id])
    # Preserve both demo identities but disable unused samples and extra admins.
    cursor.execute('''UPDATE customer SET isActive=0,authVersion=authVersion+1
        WHERE customerId NOT IN (?,?) AND isActive=1 AND (customerId<=5 OR isAdmin=1)''', account_ids)


def prepare_production():
    if os.getenv('APP_ENV') != 'production':
        raise ValueError('Production setup requires APP_ENV=production')
    secret('DB_PASSWORD')
    app_password = secret('DB_APP_PASSWORD')
    admin_password = secret('GRUK_PASSWORD', 10)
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
    from security import configure_security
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
    req = urllib.request.Request('http://127.0.0.1:5000/login', headers={
        'Host': host, 'CF-Connecting-IP': '127.0.0.1', 'X-Forwarded-Proto': 'https'})
    with urllib.request.urlopen(req, timeout=5) as response:
        if response.status != 200:
            raise RuntimeError('App health check failed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('setup', 'check', 'health'))
    action = parser.parse_args().action
    {'setup': prepare_production, 'check': check_production, 'health': health}[action]()
