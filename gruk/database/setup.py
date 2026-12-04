"""set up the store and keep data unless reset is requested"""

import argparse
import os
from pathlib import Path
import re

from gruk.database.connection import get_connection
from gruk.database.seed import seed_store
from gruk.database.migrations import MIGRATIONS
from gruk.database.accounts import gruk_password, prepare_account

SCHEMA = Path(__file__).resolve().with_name('store-schema.sql')
# drop child tables first and only reset known tables
STORE_TABLES = ('review', 'shipment', 'productinventory', 'warehouse', 'orderproduct',
                'incart', 'product', 'category', 'ordersummary', 'paymentmethod', 'customer')
VERSION = max(MIGRATIONS)
ROUND_TABLES = ('auction_request_receipt', 'auction_bid', 'auction_round',
                'auction_presence', 'auction_room')
SUPPORT_TABLES = ROUND_TABLES + ('auction_item_line', 'auction_event_item', 'auction_item',
                               'auction_participant', 'auction_event', 'request_limit', 'schema_version')


def database_name(value=None):
    name = os.getenv('DB_NAME', 'orders') if value is None else value
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}', name) or name.lower() in {
            'master', 'model', 'msdb', 'tempdb'}:
        raise ValueError('Use a non-system database name containing letters, numbers and underscores')
    return name


def ensure_database(name):
    """create the database once, outside the setup transaction"""
    name = database_name(name)
    connection = get_connection('master', autocommit=True)
    locked = False
    try:
        cursor = connection.cursor()
        cursor.execute('''DECLARE @result int;
            EXEC @result = sys.sp_getapplock @Resource=?, @LockMode='Exclusive',
                @LockOwner='Session', @LockTimeout=30000;
            IF @result < 0 THROW 51000, 'Database creation lock unavailable', 1;''',
                       ['gruk-create-' + name.lower()])
        locked = True
        if cursor.execute('SELECT DB_ID(?)', name).fetchone()[0] is None:
            # the database name was checked above
            cursor.execute(f'CREATE DATABASE [{name}]')
    finally:
        try:
            if locked:
                connection.cursor().execute("EXEC sys.sp_releaseapplock @Resource=?, @LockOwner='Session'",
                                            ['gruk-create-' + name.lower()])
        finally:
            connection.close()


def validate_schema(cursor, schema):
    """check old store columns before adding migrations"""
    for table, body in re.findall(r'CREATE TABLE (\w+)\s*\((.*?)\n\);', schema, re.S):
        expected = {line.split()[0].lower() for line in body.splitlines()
                    if line.strip() and line.split()[0].upper() not in ('PRIMARY', 'FOREIGN', 'ON', 'CONSTRAINT')}
        actual = {row[0].lower() for row in cursor.execute(
            'SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA=\'dbo\' AND TABLE_NAME=?', table)}
        if not expected <= actual:
            raise ValueError(f'Incompatible store table: {table}; no changes saved')


def setup_database(database=None, *, reset=False, configure_admin=False):
    name = database_name(database)
    admin_password = gruk_password() if configure_admin else None
    schema = SCHEMA.read_text(encoding='utf-8-sig')
    ensure_database(name)
    connection = get_connection(name, autocommit=True)
    try:
        cursor = connection.cursor()
        cursor.execute('''SET XACT_ABORT ON;
            BEGIN TRANSACTION;
            DECLARE @result int;
            EXEC @result = sys.sp_getapplock @Resource='gruk-schema', @LockMode='Exclusive',
                @LockOwner='Transaction', @LockTimeout=30000;
            IF @result < 0 THROW 51000, 'Store setup lock unavailable', 1;''')
        tables = {row[0] for row in cursor.execute(
            "SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo')")}
        known = set(STORE_TABLES) | set(SUPPORT_TABLES)
        if tables - known:
            raise ValueError('Unrecognized tables; use the matching application version before setup/reset')
        versions = []
        if 'schema_version' in tables:
            versions = [row[0] for row in cursor.execute('SELECT version FROM schema_version ORDER BY version')]
            if not versions or versions != list(range(1, max(versions) + 1)) or max(versions) > VERSION:
                raise ValueError('Unsupported database version; no changes saved')
        if reset:
            for table in (*SUPPORT_TABLES, *STORE_TABLES):
                cursor.execute(f'DROP TABLE IF EXISTS dbo.[{table}]')
            tables = set()
            versions = []
        if not tables:
            cursor.execute(schema)
            seed_store(cursor)
            result = 'Fantasy store initialized'
        else:
            if set(STORE_TABLES) - tables:
                raise ValueError('Incomplete store schema; no changes saved')
            validate_schema(cursor, schema)
            result = 'Existing store preserved'
        if 'schema_version' not in tables:
            # record the original schema without changing its data
            cursor.execute('''CREATE TABLE schema_version (
                version int PRIMARY KEY, applied_at datetime2 NOT NULL DEFAULT SYSUTCDATETIME());
                INSERT INTO schema_version(version) VALUES (1);''')
            versions = [1]
        for version, migrate in sorted(MIGRATIONS.items()):
            if version not in versions:
                migrate(cursor)
                cursor.execute('INSERT INTO schema_version(version) VALUES (?)', version)
        if cursor.execute("SELECT OBJECT_ID('dbo.request_limit', 'U')").fetchone()[0] is None:
            raise ValueError('Incomplete request-limit schema; no changes saved')
        if VERSION >= 6:
            auction_tables = ('auction_event', 'auction_participant')
            if VERSION >= 7:
                auction_tables += ('auction_item', 'auction_event_item')
            if VERSION >= 8:
                auction_tables += ('auction_item_line',)
            if VERSION >= 10:
                auction_tables += ROUND_TABLES
            for table in auction_tables:
                if cursor.execute('SELECT OBJECT_ID(?, \'U\')', 'dbo.' + table).fetchone()[0] is None:
                    raise ValueError('Incomplete auction schema; no changes saved')
            if VERSION >= 10:
                for table, column in (('auction_participant', 'seat'), ('auction_participant', 'isEligible')):
                    if cursor.execute('SELECT COL_LENGTH(?, ?)', 'dbo.' + table, column).fetchone()[0] is None:
                        raise ValueError(f'Missing auction column: {table}.{column}; no changes saved')
        if configure_admin:
            prepare_account(cursor, 'gruk', admin_password, True)
        cursor.execute('COMMIT TRANSACTION')
        return f'{result}; schema version {VERSION}'
    except Exception:
        connection.cursor().execute('IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION')
        raise
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', default=os.getenv('DB_NAME', 'orders'))
    parser.add_argument('--reset', action='store_true', help='Delete store records and restore fantasy fixtures')
    parser.add_argument('--confirm-reset', help='Repeat the database name to authorize a destructive reset')
    parser.add_argument('--configure-admin', action='store_true',
                        help='Apply private GRUK_PASSWORD without resetting store data')
    args = parser.parse_args()
    if args.reset and args.confirm_reset != args.database:
        parser.error('--reset requires --confirm-reset with the exact database name')
    print(setup_database(args.database, reset=args.reset, configure_admin=args.configure_admin))


if __name__ == '__main__':
    main()
