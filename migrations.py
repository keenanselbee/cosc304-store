"""Versioned database upgrades; called inside database_setup's transaction."""
import os
import secrets
from passwords import hash_password


def secure_accounts(cursor):
    cursor.execute('''ALTER TABLE customer ALTER COLUMN password varchar(255);
        ALTER TABLE customer ADD isAdmin bit NOT NULL DEFAULT 0,
            isActive bit NOT NULL DEFAULT 1, authVersion int NOT NULL DEFAULT 1;''')
    accounts = list(cursor.execute('SELECT customerId, password FROM customer'))
    for customer_id, password in accounts:
        cursor.execute('UPDATE customer SET password=?, isActive=? WHERE customerId=?',
                       [hash_password(password or secrets.token_urlsafe(32)), bool(password), customer_id])
    # The shared Gruk login is convenient only for local demonstrations.
    if os.getenv('APP_ENV', 'development') == 'development':
        cursor.execute("UPDATE customer SET isAdmin=1 WHERE userid='gruk'")
    else:
        cursor.execute("UPDATE customer SET isActive=0 WHERE userid IN ('gruk','grog','borga','cinder','drog','elara')")


def request_counters(cursor):
    cursor.execute('''CREATE TABLE request_limit (
        limitKey char(64) NOT NULL PRIMARY KEY,
        hits int NOT NULL CHECK (hits > 0),
        expiresAt datetime2 NOT NULL);
        CREATE INDEX IX_request_limit_expiry ON request_limit(expiresAt);''')


MIGRATIONS = {2: secure_accounts, 3: request_counters}
