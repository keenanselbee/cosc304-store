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


def auction_catalogue(cursor):
    cursor.execute('''CREATE TABLE auction_item (
        itemId int IDENTITY PRIMARY KEY,
        slug varchar(64) NOT NULL UNIQUE,
        itemName nvarchar(120) NOT NULL,
        kind varchar(12) NOT NULL CHECK (kind IN ('Weapon','Grimoire','Reagent','Relic')),
        description nvarchar(600) NOT NULL,
        imagePath varchar(180) NOT NULL,
        effectKey varchar(16) NOT NULL CHECK (effectKey IN ('none','lightning')),
        displayHeight smallint NOT NULL CHECK (displayHeight BETWEEN 100 AND 260),
        introduction nvarchar(240) NOT NULL,
        salesPitch nvarchar(240) NOT NULL);
        CREATE TABLE auction_event_item (
        eventId int NOT NULL REFERENCES auction_event(eventId),
        itemId int NOT NULL REFERENCES auction_item(itemId),
        position int NOT NULL CHECK (position>0),
        isEnabled bit NOT NULL DEFAULT 1,
        PRIMARY KEY (eventId,itemId),
        UNIQUE (eventId,position));''')


def talking_collectibles(cursor):
    from gruk.database.auction_catalogue import load_catalogue, import_catalogue
    cursor.execute('''ALTER TABLE auction_item ADD
        presentation varchar(12) NOT NULL DEFAULT 'floating'
            CHECK (presentation IN ('floating','seated')),
        speakerName nvarchar(80) NOT NULL DEFAULT '';
        CREATE TABLE auction_item_line (
        itemId int NOT NULL REFERENCES auction_item(itemId),
        lineNumber smallint NOT NULL CHECK (lineNumber BETWEEN 1 AND 20),
        cue varchar(12) NOT NULL CHECK (cue IN ('reply','idle','bid','sold')),
        lineText nvarchar(240) NOT NULL,
        PRIMARY KEY (itemId,lineNumber));''')
    event = cursor.execute('SELECT eventId FROM auction_event WHERE isOpen=1').fetchone()
    if event:
        # Seed new collectibles only; preserve any existing catalogue edits.
        existing = {row[0] for row in cursor.execute('SELECT slug FROM auction_item')}
        import_catalogue(cursor, [item for item in load_catalogue()
                                  if item['slug'] not in existing], event[0])


def host_auction_allowance(cursor):
    """Permit the host's fixed allowance; preserve spending and customer balances."""
    # Migration 6 used an automatically named column CHECK. Resolve that name
    # from SQL metadata rather than relying on a database-specific generated name.
    checks = list(cursor.execute('''SELECT name FROM sys.check_constraints
        WHERE parent_object_id=OBJECT_ID('auction_participant')
          AND parent_column_id=COLUMNPROPERTY(OBJECT_ID('auction_participant'),'startingEars','ColumnId')'''))
    for (name,) in checks:
        cursor.execute('ALTER TABLE auction_participant DROP CONSTRAINT [' + name.replace(']', ']]') + ']')
    cursor.execute('''ALTER TABLE auction_participant ADD CONSTRAINT CK_auction_starting_ears
        CHECK (startingEars BETWEEN 40 AND 1000 OR startingEars=56723)''')
    # Run once as a versioned upgrade. Preserve ears already spent; normal joins
    # and restarts never top up an existing participant.
    cursor.execute('''UPDATE p SET balance=p.balance+(56723-p.startingEars), startingEars=56723
        FROM auction_participant p JOIN customer c ON c.customerId=p.customerId
        JOIN auction_event e ON e.eventId=p.eventId
        WHERE c.isAdmin=1 AND e.isOpen=1 AND p.startingEars<>56723''')


MIGRATIONS = {2: secure_accounts, 3: request_counters, 4: shipment_orders, 5: checkout_requests,
              6: customer_auction_accounts, 7: auction_catalogue, 8: talking_collectibles,
              9: host_auction_allowance}
