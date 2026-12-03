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
    # TODO: set up or upgrade the database in one transaction
    pass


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
