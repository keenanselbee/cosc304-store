"""Versioned database upgrades; called inside database_setup's transaction."""
import os
import secrets
from gruk.security.passwords import hash_password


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


def shipment_orders(cursor):
    """Link shipments to orders without removing historical shipment records."""
    cursor.execute('''ALTER TABLE shipment ADD orderId int NULL;
        ALTER TABLE shipment ADD CONSTRAINT FK_shipment_order
            FOREIGN KEY (orderId) REFERENCES ordersummary(orderId);''')
    # Earlier routes recorded only "Order <id>" in the description. Link the first
    # matching shipment; preserve any historical duplicates as unlinked records.
    cursor.execute('''WITH existing AS (
        SELECT s.shipmentId, o.orderId,
            ROW_NUMBER() OVER (PARTITION BY o.orderId ORDER BY s.shipmentId) AS position
        FROM shipment s JOIN ordersummary o
          ON s.shipmentDesc = CONCAT('Order ', o.orderId)
        WHERE s.warehouseId = 1)
        UPDATE s SET orderId=e.orderId
        FROM shipment s JOIN existing e ON e.shipmentId=s.shipmentId
        WHERE e.position=1;''')
    cursor.execute('''CREATE UNIQUE INDEX UX_shipment_order
        ON shipment(orderId) WHERE orderId IS NOT NULL;''')


def checkout_requests(cursor):
    """Old orders have no request key; new checkouts can commit only once."""
    cursor.execute('ALTER TABLE ordersummary ADD checkoutKey char(32) NULL;')
    cursor.execute('''CREATE UNIQUE INDEX UX_order_checkout
        ON ordersummary(customerId, checkoutKey) WHERE checkoutKey IS NOT NULL;''')


def customer_auction_accounts(cursor):
    # Fail atomically on ambiguous legacy usernames instead of silently renaming owners.
    cursor.execute('ALTER TABLE customer ALTER COLUMN userid nvarchar(24) COLLATE Latin1_General_100_CI_AS NULL;')
    cursor.execute('CREATE UNIQUE INDEX UX_customer_username ON customer(userid) WHERE userid IS NOT NULL;')
    cursor.execute("UPDATE customer SET isActive=0,isAdmin=0,authVersion=authVersion+1 WHERE userid='grog';")
    cursor.execute('''CREATE TABLE auction_event (
        eventId int IDENTITY PRIMARY KEY,
        eventName nvarchar(80) NOT NULL,
        isOpen bit NOT NULL DEFAULT 0);
        CREATE UNIQUE INDEX UX_auction_open_event ON auction_event(isOpen) WHERE isOpen=1;
        INSERT INTO auction_event(eventName,isOpen) VALUES ('Gruk''s back room',1);
        CREATE TABLE auction_participant (
        eventId int NOT NULL REFERENCES auction_event(eventId),
        customerId int NOT NULL REFERENCES customer(customerId),
        elfCount varchar(12) NOT NULL CHECK (elfCount IN ('dozens','hundreds','lost-count')),
        startingEars int NOT NULL CHECK (startingEars BETWEEN 40 AND 1000),
        balance int NOT NULL CHECK (balance>=0),
        joinedAt datetime2 NOT NULL DEFAULT SYSUTCDATETIME(),
        PRIMARY KEY (eventId,customerId));''')


MIGRATIONS = {2: secure_accounts, 3: request_counters, 4: shipment_orders, 5: checkout_requests,
              6: customer_auction_accounts}
