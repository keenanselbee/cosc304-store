"""Setup/reset verification uses only disposable test_setup_* databases."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import hashlib
import json
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

from app import app
from gruk.database.connection import get_connection
from gruk.database.setup import ensure_database, setup_database, STORE_TABLES, SCHEMA, VERSION
from gruk.database.seed import seed_store
from gruk.security.passwords import verify_password
from gruk.deployment import prepare_demo_accounts
from gruk.database.migrations import MIGRATIONS
from pyodbc import IntegrityError


class DatabaseSetupTests(unittest.TestCase):
    def setUp(self):
        private_config = patch.dict(os.environ, GRUK_PASSWORD='private-gruk-test-password')
        private_config.start()
        self.addCleanup(private_config.stop)
        self.database = 'test_setup_' + uuid4().hex
        ensure_database(self.database)
        self.addCleanup(self.drop_database)

    def drop_database(self):
        # Only drop the unique database created by this test, never the project store.
        if not self.database.startswith('test_setup_') or not self.database[11:].isalnum():
            raise ValueError('Unexpected test database name')
        connection = get_connection('master', autocommit=True)
        try:
            connection.cursor().execute(f'ALTER DATABASE [{self.database}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE')
            connection.cursor().execute(f'DROP DATABASE [{self.database}]')
        finally:
            connection.close()

    def sql(self, query, parameters=()):
        connection = get_connection(self.database, autocommit=True)
        try:
            cursor = connection.cursor().execute(query, parameters)
            return [tuple(row) for row in cursor] if cursor.description else []
        finally:
            connection.close()

    def snapshot(self):
        def compact(row):
            return tuple(hashlib.sha256(value).hexdigest() if isinstance(value, bytes) else value for value in row)
        customer_columns = 'customerId,firstName,lastName,email,phonenum,address,city,state,postalCode,country,userid'
        shipment_columns = 'shipmentId,shipmentDate,shipmentDesc,warehouseId'
        order_columns = 'orderId,orderDate,totalAmount,shiptoAddress,shiptoCity,shiptoState,shiptoPostalCode,shiptoCountry,customerId'
        return {table: sorted((compact(row) for row in self.sql('SELECT ' +
                (customer_columns if table == 'customer' else shipment_columns if table == 'shipment'
                 else order_columns if table == 'ordersummary' else '*')
                + ' FROM ' + table)), key=repr)
                for table in STORE_TABLES}

    def table_snapshot(self, table):
        columns = [row[0] for row in self.sql('SELECT QUOTENAME(name) FROM sys.columns WHERE object_id=OBJECT_ID(?) ORDER BY column_id', table)]
        query = 'SELECT ' + ','.join(columns) + ' FROM ' + table
        return query, self.sql(query)

    def test_fresh_seed_reset_and_images_match(self):
        setup_database(self.database)
        before = self.snapshot()
        self.assertEqual({r[1] for r in before['category']}, {'Weapons', 'Armour', 'Potions', 'Adventuring Gear', 'Magic & Curios', 'Past Stock'})
        self.assertEqual(len(before['product']), 29)
        self.assertEqual(len(before['customer']), 5)
        username, password, admin, active = self.sql(
            'SELECT userid,password,isAdmin,isActive FROM customer WHERE customerId=2')[0]
        self.assertEqual(username, 'grog')
        self.assertTrue(verify_password(password, 'ale'))
        self.assertFalse(admin)
        self.assertFalse(active)
        self.assertEqual(len(before['ordersummary']), 5)
        images = self.sql('SELECT productImageURL, productImage FROM product WHERE productId <= 8')
        self.assertEqual(len(images), 8)
        self.assertTrue(all(url.startswith('images/products/') and data.startswith(b'\x89PNG') for url, data in images))
        totals = self.sql('''SELECT o.orderId FROM ordersummary o JOIN orderproduct p ON o.orderId=p.orderId
                            GROUP BY o.orderId,o.totalAmount HAVING o.totalAmount<>SUM(p.price*p.quantity)''')
        self.assertEqual(totals, [])
        self.assertEqual(self.sql('SELECT totalAmount, shiptoAddress FROM ordersummary WHERE orderId=1'),
                         [(Decimal('95'), '8 Anvil Lane')])
        for order_id, can_ship in ((1, True), (3, False)):
            shortages = self.sql('''SELECT p.productId FROM orderproduct p LEFT JOIN productinventory i
                ON i.productId=p.productId AND i.warehouseId=1
                WHERE p.orderId=? AND (i.quantity IS NULL OR i.quantity<p.quantity)''', [order_id])
            self.assertEqual(not shortages, can_ship)
        self.sql("UPDATE product SET productPrice=999 WHERE productId=1")
        setup_database(self.database, reset=True)
        self.assertEqual(self.snapshot(), before)

    def test_shipment_migration_preserves_history_and_enforces_order_link(self):
        previous = {v: migrate for v, migrate in MIGRATIONS.items() if v < 4}
        with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), \
                patch('gruk.database.setup.VERSION', 3):
            setup_database(self.database)
        self.sql("""INSERT INTO shipment(shipmentDate,shipmentDesc,warehouseId)
            VALUES ('2026-01-01','Order 1',1), ('2026-01-02','Order 1',1),
                   ('2026-01-03','Unrelated shipment',1)""")
        before = self.snapshot()
        setup_database(self.database)
        self.assertEqual(self.snapshot(), before)
        links = self.sql('SELECT orderId FROM shipment ORDER BY shipmentId')
        self.assertEqual(links, [(1,), (None,), (None,)])
        for order_id in (1, 2147483647):
            with self.subTest(order_id=order_id), self.assertRaises(IntegrityError):
                self.sql('INSERT INTO shipment(warehouseId,orderId) VALUES (1,?)', [order_id])
        setup_database(self.database)
        self.assertEqual(self.sql('SELECT orderId FROM shipment ORDER BY shipmentId'), links)

    def test_checkout_migration_preserves_orders_and_enforces_unique_requests(self):
        previous = {v: migrate for v, migrate in MIGRATIONS.items() if v < 5}
        with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), \
                patch('gruk.database.setup.VERSION', 4):
            setup_database(self.database)
        before = self.snapshot()
        setup_database(self.database)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.sql('SELECT COUNT(*) FROM ordersummary WHERE checkoutKey IS NOT NULL'), [(0,)])
        key = 'a' * 32
        self.sql('UPDATE ordersummary SET checkoutKey=? WHERE orderId=1', [key])
        customer = self.sql('SELECT customerId FROM ordersummary WHERE orderId=1')[0][0]
        with self.assertRaises(IntegrityError):
            self.sql('INSERT INTO ordersummary(customerId,checkoutKey) VALUES (?,?)', [customer, key])
        setup_database(self.database)
        self.assertEqual(self.sql('SELECT checkoutKey FROM ordersummary WHERE orderId=1'), [(key,)])

    def test_item_migration_preserves_accounts_balances_and_catalogue_edits(self):
        previous = {v: migrate for v, migrate in MIGRATIONS.items() if v < 7}
        with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), \
                patch('gruk.database.setup.VERSION', 6):
            setup_database(self.database)
        self.sql("INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance) VALUES (1,3,'dozens',50,43)")
        before = self.snapshot()
        account = self.sql('SELECT customerId,password,authVersion FROM customer')
        participation_sql = 'SELECT eventId,customerId,elfCount,startingEars,balance,joinedAt FROM auction_participant'
        participation = self.sql(participation_sql)
        setup_database(self.database)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.sql('SELECT customerId,password,authVersion FROM customer'), account)
        self.assertEqual(self.sql(participation_sql), participation)
        self.assertEqual(self.sql('SELECT seat,isEligible FROM auction_participant'), [(None, True)])
        self.sql("UPDATE auction_item SET itemName='Private catalogue edit' WHERE slug='thundergrumble'")
        setup_database(self.database)
        self.assertEqual(self.sql("SELECT itemName FROM auction_item WHERE slug='thundergrumble'"), [('Private catalogue edit',)])

    def test_talking_item_upgrade_preserves_version_seven_catalogue(self):
        previous = {v: migrate for v, migrate in MIGRATIONS.items() if v < 8}
        with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), \
                patch('gruk.database.setup.VERSION', 7):
            setup_database(self.database)
        self.sql('''INSERT INTO auction_item(slug,itemName,kind,description,imagePath,effectKey,
                    displayHeight,introduction,salesPitch)
                    VALUES ('thundergrumble','Private sword name','Weapon','Edited description',
                    'images/auction/items/thundergrumble.png','lightning',155,'Hello','My pitch')''')
        self.sql('INSERT INTO auction_event_item(eventId,itemId,position) VALUES (1,1,1)')
        setup_database(self.database)
        self.assertEqual(self.sql("SELECT itemName,introduction FROM auction_item WHERE slug='thundergrumble'"),
                         [('Private sword name', 'Hello')])
        self.assertEqual(self.sql("SELECT presentation FROM auction_item WHERE slug='ronni-the-witch'"), [('seated',)])
        self.assertEqual(self.sql('''SELECT COUNT(*) FROM auction_item_line AS l
            JOIN auction_item AS i ON i.itemId=l.itemId
            WHERE i.slug='ronni-the-witch' '''), [(8,)])

    def test_host_allowance_upgrade_preserves_spending_and_rolls_back(self):
        previous = {v: migrate for v, migrate in MIGRATIONS.items() if v < 9}
        with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), \
                patch('gruk.database.setup.VERSION', 8):
            setup_database(self.database)
        self.sql("""INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance)
            VALUES (1,1,'dozens',50,43), (1,3,'hundreds',250,200)""")
        before = self.snapshot()
        old = self.sql('SELECT * FROM auction_participant ORDER BY customerId')
        upgrade = MIGRATIONS[9]
        def fail_after_upgrade(cursor):
            upgrade(cursor)
            raise RuntimeError('Simulated upgrade failure')
        with patch.dict(MIGRATIONS, {9: fail_after_upgrade}), self.assertRaises(RuntimeError):
            setup_database(self.database)
        self.assertEqual(self.sql('SELECT * FROM auction_participant ORDER BY customerId'), old)
        self.assertEqual(self.sql('SELECT MAX(version) FROM schema_version'), [(8,)])
        with self.assertRaises(IntegrityError):
            self.sql('UPDATE auction_participant SET startingEars=56723 WHERE customerId=1')
        setup_database(self.database)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.sql('SELECT customerId,startingEars,balance FROM auction_participant ORDER BY customerId'),
                         [(1,56723,56716), (3,250,200)])
        self.assertEqual(self.sql('SELECT eventId,customerId,elfCount,joinedAt FROM auction_participant ORDER BY customerId'),
                         [(r[0],r[1],r[2],r[5]) for r in old])
        for invalid in (39, 1001, 56724):
            with self.assertRaises(IntegrityError):
                self.sql('UPDATE auction_participant SET startingEars=? WHERE customerId=1', [invalid])
        self.sql('UPDATE auction_participant SET balance=56000 WHERE customerId=1')
        setup_database(self.database)
        self.assertEqual(self.sql('SELECT balance FROM auction_participant WHERE customerId=1'), [(56000,)])

    def test_private_admin_seed_reset_and_explicit_update_preserve_store(self):
        setup_database(self.database)
        query = "SELECT password,authVersion FROM customer WHERE userid='gruk'"
        before = self.snapshot()
        initial = self.sql(query)[0]
        self.assertTrue(verify_password(initial[0], 'private-gruk-test-password'))
        self.assertFalse(verify_password(initial[0], 'axe'))
        replacement = 'longer-private-test-password-' * 2
        with patch.dict(os.environ, GRUK_PASSWORD=replacement):
            setup_database(self.database)
            self.assertEqual(self.sql(query)[0], initial)
            setup_database(self.database, configure_admin=True)
            changed = self.sql(query)[0]
            self.assertTrue(verify_password(changed[0], replacement))
            self.assertEqual(changed[1], initial[1] + 1)
            self.assertEqual(self.snapshot(), before)
            setup_database(self.database, configure_admin=True)
            self.assertEqual(self.sql(query)[0], changed)
            setup_database(self.database, reset=True)
            self.assertTrue(verify_password(self.sql(query)[0][0], replacement))

    def test_invalid_private_password_cannot_reset_or_reconfigure_store(self):
        setup_database(self.database)
        before = self.snapshot()
        accounts = self.sql('SELECT * FROM customer ORDER BY customerId')
        for password in ('', 'axe', 'replace-with-private-password', 'x' * 129):
            with patch.dict(os.environ, GRUK_PASSWORD=password):
                for action in ({'reset': True}, {'configure_admin': True}):
                    with self.assertRaisesRegex(ValueError, 'GRUK_PASSWORD'):
                        setup_database(self.database, **action)
                    self.assertEqual(self.snapshot(), before)
                    self.assertEqual(self.sql('SELECT * FROM customer ORDER BY customerId'), accounts)

    def test_production_disables_grog_and_preserves_private_gruk(self):
        with patch.dict(os.environ, APP_ENV='production'):
            setup_database(self.database)
        before = self.snapshot()
        # Cover first provisioning and recovery from a disabled/elevated Grog.
        for corrupt_grog in (False, True):
            if corrupt_grog:
                self.sql("UPDATE customer SET isAdmin=1,isActive=0,password='old' WHERE userid='grog'")
            connection = get_connection(self.database)
            try:
                prepare_demo_accounts(connection.cursor(), 'private-gruk-test-password')
                connection.commit()
                accounts = self.sql('SELECT userid,password,isAdmin,isActive,authVersion FROM customer ORDER BY customerId')
                self.assertTrue(verify_password(accounts[0][1], 'private-gruk-test-password'))
                self.assertFalse(verify_password(accounts[0][1], 'axe'))
                self.assertEqual(accounts[0][2:4], (True, True))
                self.assertEqual(accounts[1][0], 'grog')
                self.assertEqual(accounts[1][2:4], (False, False))
                self.assertTrue(all(not row[3] for row in accounts[2:]))
                prepare_demo_accounts(connection.cursor(), 'private-gruk-test-password')
                connection.commit()
                self.assertEqual(self.sql('SELECT userid,password,isAdmin,isActive,authVersion FROM customer ORDER BY customerId'), accounts)
                self.assertEqual(self.snapshot(), before)
            finally:
                connection.close()

    def test_migration_and_repeated_startup_preserve_customized_store(self):
        self.sql(SCHEMA.read_text(encoding='utf-8-sig'))
        connection = get_connection(self.database)
        try:
            seed_store(connection.cursor())
            connection.commit()
        finally:
            connection.close()
        self.sql("UPDATE product SET productName='Customized axe', productPrice=87 WHERE productId=1")
        self.sql("UPDATE customer SET password='changed', address='Saved new address' WHERE customerId=1")
        self.sql('UPDATE productinventory SET quantity=2 WHERE productId=1')
        self.sql('UPDATE orderproduct SET price=11 WHERE orderId=1 AND productId=1')
        self.sql('UPDATE ordersummary SET totalAmount=66 WHERE orderId=1')
        before = self.snapshot()
        for _ in range(2):
            setup_database(self.database)
            self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.sql('SELECT version FROM schema_version ORDER BY version'), [(v,) for v in range(1, VERSION + 1)])
        stored = self.sql('SELECT password FROM customer WHERE customerId=1')[0][0]
        self.assertNotEqual(stored, 'changed')
        self.assertTrue(stored.startswith('$argon2id$'))
        self.assertTrue(verify_password(stored, 'changed'))

    def test_failed_reset_restores_existing_tables_and_data(self):
        setup_database(self.database)
        before = self.snapshot()

        def fail_mid_seed(cursor):
            cursor.execute("INSERT INTO category(categoryName) VALUES ('Partial')")
            raise RuntimeError('Simulated seed failure')

        with patch('gruk.database.setup.seed_store', side_effect=fail_mid_seed):
            with self.assertRaisesRegex(RuntimeError, 'Simulated'):
                setup_database(self.database, reset=True)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.sql('SELECT version FROM schema_version ORDER BY version'), [(v,) for v in range(1, VERSION + 1)])

    def test_failed_first_seed_leaves_empty_database_and_can_retry(self):
        with patch('gruk.database.setup.seed_store', side_effect=RuntimeError('Missing artwork')):
            with self.assertRaises(RuntimeError):
                setup_database(self.database)
        self.assertEqual(self.sql('SELECT name FROM sys.tables'), [])
        setup_database(self.database)
        self.assertEqual(self.sql('SELECT COUNT(*) FROM product'), [(29,)])

    def test_incompatible_schema_is_not_adopted_or_reseeded(self):
        self.sql('CREATE TABLE product(productId int); INSERT INTO product VALUES (42)')
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            setup_database(self.database)
        self.assertEqual(self.sql('SELECT * FROM product'), [(42,)])
        self.assertEqual(self.sql("SELECT name FROM sys.tables WHERE name='schema_version'"), [])

    def test_future_version_blocks_startup_and_reset(self):
        setup_database(self.database)
        self.sql('INSERT INTO schema_version(version) VALUES (99)')
        before = self.snapshot()
        for reset in (False, True):
            with self.assertRaisesRegex(ValueError, 'Unsupported'):
                setup_database(self.database, reset=reset)
        self.assertEqual(self.snapshot(), before)

    def test_concurrent_initialization_seeds_only_once(self):
        self.drop_database()  # Exercise concurrent CREATE DATABASE as well as seeding.
        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(lambda _: setup_database(self.database), range(2)))
        self.assertEqual(sum('initialized' in result for result in results), 1)
        self.assertEqual(self.sql('SELECT COUNT(*) FROM product'), [(29,)])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM ordersummary'), [(5,)])

    def test_reset_route_uses_shared_seed_and_rolls_back_failure(self):
        setup_database(self.database)
        client = app.test_client()
        with client.session_transaction() as session:
            session.update(authenticatedUser='gruk', customer_id=1, auth_version=1, tools_csrf='test-reset-token')
        with patch.dict(os.environ, DB_NAME=self.database):
            before = self.snapshot()
            with patch('gruk.database.setup.seed_store', side_effect=RuntimeError('Failure')), self.assertLogs(app.logger, level='ERROR'):
                self.assertEqual(client.post('/loaddata', data={'csrf_token': 'test-reset-token'}).status_code, 500)
            self.assertEqual(self.snapshot(), before)
            self.sql('UPDATE productinventory SET quantity=0 WHERE productId=1')
            self.assertEqual(client.post('/loaddata', data={'csrf_token': 'test-reset-token'}).status_code, 200)
            self.assertEqual(self.snapshot(), before)

    def test_system_or_unsafe_database_names_rejected_before_connecting(self):
        with patch('gruk.database.setup.get_connection') as connect:
            for name in ('', 'master', 'tempdb', 'orders]; DROP DATABASE orders;--', '../orders'):
                with self.assertRaises(ValueError):
                    setup_database(name, reset=True)
            connect.assert_not_called()

    def test_award_upgrade_preserves_versions_nine_and_ten_without_reimport_or_debit(self):
        for version in (9, 10):
            with self.subTest(version=version):
                self.drop_database()
                ensure_database(self.database)
                previous = {v: migrate for v, migrate in MIGRATIONS.items() if v <= version}
                with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), \
                        patch('gruk.database.setup.VERSION', version):
                    setup_database(self.database, reset=True)
                self.sql("INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance) VALUES(1,3,'dozens',50,43)")
                self.sql("UPDATE auction_item SET itemName='Preserved custom title' WHERE slug='thundergrumble'")
                self.sql('UPDATE auction_event_item SET isEnabled=0 WHERE position=1')
                item_id = self.sql("SELECT itemId FROM auction_item WHERE slug='thundergrumble'")[0][0]
                old_rounds = []
                old_columns = None
                if version == 10:
                    item = dict(id=item_id, slug='thundergrumble', name='Historical title',
                                image='images/auction/items/thundergrumble.png')
                    result = dict(round_id=1, item=item, outcome='sold', winner_id='customer:3',
                                  winner_name='Historical owner', charge=7, offer=7, settled_at=1700000000000)
                    self.sql('''INSERT INTO auction_round(eventId,generation,itemId,isCurrent,itemSnapshot,
                        settingsSnapshot,introStartedAt,leaderId,leaderName,offer,outcome,charge,settledAt,resultSnapshot)
                        VALUES(1,1,?,0,?,'{}',SYSUTCDATETIME(),3,'Historical owner',7,'sold',7,SYSUTCDATETIME(),?)''',
                        [item_id, json.dumps(item), json.dumps(result)])
                    old_rounds = self.sql('SELECT * FROM auction_round')
                    old_columns = [row[0] for row in self.sql("SELECT name FROM sys.columns WHERE object_id=OBJECT_ID('auction_round') ORDER BY column_id")]
                shop = self.snapshot()
                accounts = self.sql('SELECT customerId,password,authVersion,isAdmin,isActive FROM customer')
                participants = self.sql('SELECT eventId,customerId,startingEars,balance,joinedAt FROM auction_participant')
                lineup = self.sql('SELECT * FROM auction_event_item ORDER BY position')
                setup_database(self.database)
                self.assertEqual(self.snapshot(), shop)
                self.assertEqual(self.sql('SELECT customerId,password,authVersion,isAdmin,isActive FROM customer'), accounts)
                self.assertEqual(self.sql('SELECT eventId,customerId,startingEars,balance,joinedAt FROM auction_participant'), participants)
                self.assertEqual(self.sql('SELECT * FROM auction_event_item ORDER BY position'), lineup)
                projection = ','.join('[' + column + ']' for column in old_columns) if old_columns else '*'
                self.assertEqual(self.sql('SELECT ' + projection + ' FROM auction_round'), old_rounds)
                self.assertEqual(self.sql("SELECT itemName,deedContent,npcInterest,unsoldComment FROM auction_item WHERE itemId=?", [item_id]),
                                 [('Preserved custom title', None, 'low', None)])
                self.assertEqual(self.sql('SELECT npcId,seat,balance FROM auction_npc_participant ORDER BY npcId'),
                                 [(id_, id_-1, 100) for id_ in range(1,8)])
                awards = self.sql('SELECT awardId,roundId,customerId,charge,resultSnapshot FROM auction_award')
                if version == 10:
                    self.assertEqual(awards, [(1,1,3,7,json.dumps(result))])
                    from gruk.auction import sql_backend
                    from gruk.auction.contracts import AuctionError
                    from gruk.database.auction_catalogue import import_catalogue, load_catalogue
                    with patch.dict(os.environ, DB_NAME=self.database):
                        self.assertEqual(sql_backend.owned_image({'id': 'customer:3'}, 1), item)
                        with self.assertRaises(AuctionError) as denied:
                            sql_backend.owned_image({'id': 'customer:4'}, 1)
                        self.assertEqual(denied.exception.code, 'not_owned')
                        self.assertEqual(sql_backend.get_loot_notice({'id': 'customer:3'})['latest'], 1)
                    connection = get_connection(self.database)
                    try:
                        import_catalogue(connection.cursor(), load_catalogue(), 1)
                        connection.commit()
                    finally:
                        connection.close()
                    self.assertEqual(self.sql('SELECT * FROM auction_event_item ORDER BY position'), lineup)
                else:
                    self.assertEqual(awards, [])
                setup_database(self.database)
                self.assertEqual(self.sql('SELECT awardId,roundId,customerId,charge,resultSnapshot FROM auction_award'), awards)

    def test_award_upgrade_failure_rolls_back_all_new_tables_and_columns(self):
        previous = {v: migrate for v, migrate in MIGRATIONS.items() if v <= 10}
        with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), \
                patch('gruk.database.setup.VERSION', 10):
            setup_database(self.database)
        before = self.snapshot()
        upgrade = MIGRATIONS[11]

        def fail(cursor):
            upgrade(cursor)
            raise RuntimeError('Injected award migration failure')

        with patch.dict(MIGRATIONS, {11: fail}), self.assertRaisesRegex(RuntimeError, 'Injected award'):
            setup_database(self.database)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.sql('SELECT MAX(version) FROM schema_version'), [(10,)])
        self.assertEqual(self.sql("SELECT OBJECT_ID('auction_award'),OBJECT_ID('auction_npc_participant'),COL_LENGTH('auction_item','deedContent')"),
                         [(None,None,None)])
        setup_database(self.database)
        self.assertEqual(self.sql('SELECT MAX(version) FROM schema_version'), [(VERSION,)])

    def test_partial_award_schema_is_rejected_without_resetting_data(self):
        setup_database(self.database)
        before = self.snapshot()
        self.sql('ALTER TABLE auction_item DROP COLUMN unsoldComment')
        with self.assertRaisesRegex(ValueError, 'Missing auction column'):
            setup_database(self.database)
        self.assertEqual(self.snapshot(), before)

    def test_lifecycle_upgrade_preserves_existing_room_and_rolls_back_failure(self):
        previous = {v: migrate for v, migrate in MIGRATIONS.items() if v <= 11}
        with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), \
                patch('gruk.database.setup.VERSION', 11):
            setup_database(self.database)
        self.sql("UPDATE auction_room SET phase='gathering',paused=1,generation=7,settingsRevision=4,"
                 "deadline=DATEADD(second,20,SYSUTCDATETIME()) WHERE eventId=1")
        query = 'SELECT eventId,generation,revision,phase,paused,lineupPosition,deadline,settingsRevision,settings FROM auction_room'
        room, shop = self.sql(query), self.snapshot()
        upgrade = MIGRATIONS[12]

        def fail(cursor):
            upgrade(cursor)
            raise RuntimeError('lifecycle migration interrupted')

        with patch.dict(MIGRATIONS, {12: fail}), self.assertRaisesRegex(RuntimeError, 'lifecycle migration'):
            setup_database(self.database)
        self.assertEqual(self.sql(query), room)
        self.assertEqual(self.sql('SELECT MAX(version) FROM schema_version'), [(11,)])
        self.assertEqual(self.sql("SELECT OBJECT_ID('auction_host_operation'),COL_LENGTH('auction_room','emptyDeadline')"),
                         [(None, None)])
        setup_database(self.database)
        self.assertEqual(self.sql(query), room)
        self.assertEqual(self.snapshot(), shop)
        self.assertEqual(self.sql('SELECT hasStarted,emptyDeadline,idleSleepSeconds FROM auction_room'), [(False, None, None)])
        self.sql("UPDATE auction_room SET phase='sleeping'")
        with self.assertRaises(Exception):
            self.sql("UPDATE auction_room SET phase='unrecognized'")

    def test_adjustment_upgrade_preserves_queued_resets_and_rolls_back_failure(self):
        previous = {v: migrate for v, migrate in MIGRATIONS.items() if v <= 12}
        with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), \
                patch('gruk.database.setup.VERSION', 12):
            setup_database(self.database)
        self.sql('''INSERT INTO auction_host_operation(eventId,adminCustomerId,requestId,action,status,acceptedAt)
            VALUES (1,1,'old-reset-request','reset_room','queued',SYSUTCDATETIME())''')
        columns = 'operationId,eventId,adminCustomerId,requestId,action,status,acceptedAt,appliedAt'
        operations, shop = self.sql('SELECT ' + columns + ' FROM auction_host_operation'), self.snapshot()
        upgrade = MIGRATIONS[13]

        def fail(cursor):
            upgrade(cursor)
            raise RuntimeError('balance migration interrupted')

        with patch.dict(MIGRATIONS, {13: fail}), self.assertRaisesRegex(RuntimeError, 'balance migration'):
            setup_database(self.database)
        self.assertEqual(self.sql('SELECT MAX(version) FROM schema_version'), [(12,)])
        self.assertEqual(self.sql("SELECT OBJECT_ID('auction_adjustment_batch'),OBJECT_ID('auction_adjustment_row'),"
                                 "COL_LENGTH('auction_host_operation','error')"), [(None, None, None)])
        with self.assertRaises(Exception):
            self.sql("UPDATE auction_host_operation SET status='failed',appliedAt=SYSUTCDATETIME()")
        setup_database(self.database)
        self.assertEqual(self.snapshot(), shop)
        self.assertEqual(self.sql('SELECT ' + columns + ' FROM auction_host_operation'), operations)
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_adjustment_batch'), [(0,)])
        setup_database(self.database)
        self.assertEqual(self.sql('SELECT ' + columns + ' FROM auction_host_operation'), operations)

    def test_partial_adjustment_schema_is_rejected_without_resetting(self):
        setup_database(self.database)
        before = self.snapshot()
        self.sql('ALTER TABLE auction_adjustment_batch DROP COLUMN error')
        with self.assertRaises(Exception):
            setup_database(self.database)
        self.assertEqual(self.snapshot(), before)

    def test_npc_upgrade_preserves_human_bids_balances_and_rolls_back_failure(self):
        previous = {v: migrate for v, migrate in MIGRATIONS.items() if v <= 13}
        with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), \
                patch('gruk.database.setup.VERSION', 13):
            setup_database(self.database)
        self.sql("INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance) VALUES(1,3,'dozens',50,43)")
        item = self.sql('SELECT TOP (1) itemId FROM auction_event_item WHERE eventId=1 ORDER BY position')[0][0]
        self.sql('''INSERT INTO auction_round(eventId,generation,itemId,itemSnapshot,settingsSnapshot,
            introStartedAt,leaderId,leaderName,offer) VALUES(1,1,?,'{}','{}',SYSUTCDATETIME(),3,'Saved bidder',5)''', [item])
        self.sql("INSERT INTO auction_bid(eventId,roundId,customerId,amount,requestId) VALUES(1,1,3,5,'preserved-human-request')")
        columns = {table: ','.join('[' + row[0] + ']' for row in self.sql(
            'SELECT name FROM sys.columns WHERE object_id=OBJECT_ID(?) ORDER BY column_id', [table]))
            for table in ('auction_round','auction_bid')}
        saved = {table: self.sql('SELECT ' + projection + ' FROM ' + table) for table, projection in columns.items()}
        balances = self.sql('SELECT * FROM auction_npc_participant')
        people_query, people = self.table_snapshot('auction_participant')
        room_query, room = self.table_snapshot('auction_room')
        upgrade = MIGRATIONS[14]

        def fail(cursor):
            upgrade(cursor)
            raise RuntimeError('NPC migration interrupted')

        with patch.dict(MIGRATIONS, {14: fail}), self.assertRaisesRegex(RuntimeError, 'NPC migration'):
            setup_database(self.database)
        self.assertEqual(self.sql('SELECT MAX(version) FROM schema_version'), [(13,)])
        self.assertEqual(self.sql("SELECT COL_LENGTH('auction_round','leaderNpcId'),OBJECT_ID('auction_npc_round')"), [(None,None)])
        for _ in range(2):
            setup_database(self.database)
            for table, projection in columns.items():
                self.assertEqual(self.sql('SELECT ' + projection + ' FROM ' + table), saved[table])
            self.assertEqual(self.sql('SELECT * FROM auction_npc_participant'), balances)
            self.assertEqual(self.sql(people_query), people)
            self.assertEqual(self.sql(room_query), room)
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_npc_round'), [(0,)])
        self.assertEqual(self.sql('SELECT npcId FROM auction_bid'), [(None,)])
        with self.assertRaises(Exception):
            self.sql('UPDATE auction_bid SET npcId=1')
        with self.assertRaises(Exception):
            self.sql('UPDATE auction_round SET leaderNpcId=1')

    def test_class_actor_upgrade_preserves_data_and_rolls_back_constraints(self):
        previous = {v: migrate for v, migrate in MIGRATIONS.items() if v <= 19}
        with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), \
                patch('gruk.database.setup.VERSION', 19):
            setup_database(self.database)
        self.sql('UPDATE auction_npc_participant SET balance=17 WHERE npcId=1')
        self.sql("INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance) VALUES(1,3,'dozens',50,43)")
        people_query, people = self.table_snapshot('auction_participant')
        actors = self.sql('SELECT * FROM auction_npc_participant')
        before = self.snapshot()
        upgrade = MIGRATIONS[20]

        def fail(cursor):
            upgrade(cursor)
            raise RuntimeError('Class actor migration interrupted')

        with patch.dict(MIGRATIONS, {20: fail}), self.assertRaisesRegex(RuntimeError, 'Class actor migration'):
            setup_database(self.database)
        self.assertEqual(self.sql('SELECT MAX(version) FROM schema_version'), [(19,)])
        self.assertEqual(self.sql("SELECT COL_LENGTH('auction_participant','classDemoBonus')"), [(None,)])
        self.assertEqual(self.snapshot(), before)
        insert = '''INSERT INTO auction_npc_participant(eventId,npcId,name,seat,startingEars,balance)
            VALUES(1,?,'Classmate',?,?,?)'''
        with self.assertRaises(Exception):
            self.sql(insert, [8, 7, 50, 50])
        for _ in range(2):
            setup_database(self.database)
            self.assertEqual(self.snapshot(), before)
            self.assertEqual(self.sql(people_query), people)
            self.assertEqual(self.sql('SELECT * FROM auction_npc_participant'), actors)
            self.assertEqual(self.sql('SELECT classDemoBonus FROM auction_participant'), [(0,)])
        self.sql(insert, [8, 7, 50, 50])
        for values in ([50, 49, 50, 50], [9, 99, 50, 50], [9, 8, 50, -1]):
            with self.assertRaises(Exception):
                self.sql(insert, values)
        with self.assertRaises(Exception):
            self.sql("UPDATE auction_npc_participant SET name='Classmate' WHERE npcId=1")

    def test_triple_allowance_upgrade_preserves_old_grants_and_rolls_back_constraint(self):
        previous = {v: migrate for v, migrate in MIGRATIONS.items() if v <= 20}
        with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), \
                patch('gruk.database.setup.VERSION', 20):
            setup_database(self.database)
        self.sql("INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance,classDemoBonus) VALUES(1,3,'dozens',50,17,50)")
        people_query, people = self.table_snapshot('auction_participant')
        before = self.snapshot()
        upgrade = MIGRATIONS[21]

        def fail(cursor):
            upgrade(cursor)
            raise RuntimeError('Triple allowance migration interrupted')

        with patch.dict(MIGRATIONS, {21: fail}), self.assertRaisesRegex(RuntimeError, 'Triple allowance migration'):
            setup_database(self.database)
        self.assertEqual(self.sql('SELECT MAX(version) FROM schema_version'), [(20,)])
        self.assertEqual(self.sql(people_query), people)
        with self.assertRaises(Exception):
            self.sql('UPDATE auction_participant SET classDemoBonus=100 WHERE customerId=3')
        for _ in range(2):
            setup_database(self.database)
            self.assertEqual(self.snapshot(), before)
            self.assertEqual(self.sql(people_query), people)
        for bonus in (0, 50, 100):
            self.sql('UPDATE auction_participant SET classDemoBonus=? WHERE customerId=3', [bonus])
        for bonus in (-1, 49, 51, 150):
            with self.assertRaises(Exception):
                self.sql('UPDATE auction_participant SET classDemoBonus=? WHERE customerId=3', [bonus])
        self.assertEqual(self.sql('SELECT balance FROM auction_participant WHERE customerId=3'), [(17,)])

    def test_partial_npc_schema_fails_without_resetting_existing_data(self):
        setup_database(self.database)
        before = self.snapshot()
        self.sql('ALTER TABLE auction_npc_round DROP COLUMN nextAt')
        with self.assertRaises(Exception):
            setup_database(self.database)
        self.assertEqual(self.snapshot(), before)

    def test_scheduler_health_upgrade_preserves_data_and_rolls_back_failure(self):
        previous = {v: migrate for v, migrate in MIGRATIONS.items() if v <= 14}
        with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), \
                patch('gruk.database.setup.VERSION', 14):
            setup_database(self.database)
        self.sql("INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance) VALUES(1,3,'dozens',50,43)")
        before = self.snapshot()
        room_query, room = self.table_snapshot('auction_room')
        people_query, people = self.table_snapshot('auction_participant')
        upgrade = MIGRATIONS[15]

        def fail(cursor):
            upgrade(cursor)
            raise RuntimeError('health migration interrupted')

        with patch.dict(MIGRATIONS, {15: fail}), self.assertRaisesRegex(RuntimeError, 'health migration'):
            setup_database(self.database)
        self.assertEqual(self.sql('SELECT MAX(version) FROM schema_version'), [(14,)])
        self.assertEqual(self.sql("SELECT OBJECT_ID('auction_scheduler_state')"), [(None,)])
        for _ in range(2):
            setup_database(self.database)
            self.assertEqual(self.snapshot(), before)
            self.assertEqual(self.sql(room_query), room)
            self.assertEqual(self.sql(people_query), people)
        self.assertEqual(self.sql('SELECT eventId,heartbeatAt,failedAt,errorCode FROM auction_scheduler_state'),
                         [(1, None, None, None)])

    def test_patron_upgrade_preserves_money_and_room_and_rolls_back_failure(self):
        previous = {v: migrate for v, migrate in MIGRATIONS.items() if v <= 15}
        with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), \
                patch('gruk.database.setup.VERSION', 15):
            setup_database(self.database)
        self.sql("INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance) VALUES(1,3,'dozens',50,43)")
        before = self.snapshot()
        room_query, room = self.table_snapshot('auction_room')
        people_query, people = self.table_snapshot('auction_participant')
        upgrade = MIGRATIONS[16]

        def fail(cursor):
            upgrade(cursor)
            raise RuntimeError('patron migration interrupted')

        with patch.dict(MIGRATIONS, {16: fail}), self.assertRaisesRegex(RuntimeError, 'patron migration'):
            setup_database(self.database)
        self.assertEqual(self.sql('SELECT MAX(version) FROM schema_version'), [(15,)])
        self.assertEqual(self.sql("SELECT OBJECT_ID('auction_patron_history'),OBJECT_ID('auction_patron_decision')"), [(None, None)])
        self.assertEqual(self.snapshot(), before)
        for _ in range(2):
            setup_database(self.database)
            self.assertEqual(self.snapshot(), before)
            self.assertEqual(self.sql(room_query), room)
            self.assertEqual(self.sql(people_query), people)
            self.assertEqual(self.sql('SELECT * FROM auction_patron_history'), [])
            self.assertEqual(self.sql('SELECT * FROM auction_patron_decision'), [])

    def test_partial_patron_schema_is_rejected_without_reset(self):
        setup_database(self.database)
        before = self.snapshot()
        self.sql('DROP TABLE auction_patron_decision')
        with self.assertRaises(Exception):
            setup_database(self.database)
        self.assertEqual(self.snapshot(), before)

    def test_presentation_upgrade_preserves_room_money_and_round_snapshots(self):
        previous = {v: migrate for v, migrate in MIGRATIONS.items() if v <= 16}
        with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), \
                patch('gruk.database.setup.VERSION', 16):
            setup_database(self.database)
        self.sql("INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance) VALUES(1,3,'dozens',50,43)")
        item = self.sql('SELECT TOP (1) itemId FROM auction_event_item WHERE eventId=1 ORDER BY position')[0][0]
        self.sql('''INSERT INTO auction_round(eventId,generation,itemId,itemSnapshot,settingsSnapshot,introStartedAt)
            VALUES(1,1,?,'{}','{}',SYSUTCDATETIME())''', item)
        before = self.snapshot()
        snapshots = [self.table_snapshot(table) for table in ('auction_room', 'auction_round', 'auction_participant')]
        upgrade = MIGRATIONS[17]

        def fail(cursor):
            upgrade(cursor)
            raise RuntimeError('presentation migration interrupted')

        with patch.dict(MIGRATIONS, {17: fail}), self.assertRaisesRegex(RuntimeError, 'presentation migration'):
            setup_database(self.database)
        self.assertEqual(self.sql('SELECT MAX(version) FROM schema_version'), [(16,)])
        self.assertEqual(self.sql("SELECT COL_LENGTH('auction_room','presentationState'),COL_LENGTH('auction_round','dialogueState')"), [(None, None)])
        for _ in range(2):
            setup_database(self.database)
            self.assertEqual(self.snapshot(), before)
            for query, values in snapshots:
                self.assertEqual(self.sql(query), values)
            self.assertEqual(self.sql('SELECT presentationState FROM auction_room'), [(None,)])
            self.assertEqual(self.sql('SELECT dialogueState,dialogueNextAt FROM auction_round'), [(None, None)])

    def test_partial_presentation_schema_is_rejected_without_reset(self):
        setup_database(self.database)
        before = self.snapshot()
        self.sql('ALTER TABLE auction_round DROP COLUMN dialogueNextAt')
        with self.assertRaises(Exception):
            setup_database(self.database)
        self.assertEqual(self.snapshot(), before)

    def test_deed_queue_upgrade_preserves_data_and_failed_upgrade_rolls_back(self):
        previous = {v: migrate for v, migrate in MIGRATIONS.items() if v <= 17}
        with patch.dict('gruk.database.setup.MIGRATIONS', previous, clear=True), patch('gruk.database.setup.VERSION', 17):
            setup_database(self.database)
        self.sql("INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance) VALUES(1,3,'dozens',50,43)")
        self.sql('''INSERT INTO auction_award(eventId,itemId,customerId,ownerName,source,
            grantCustomerId,charge,awardedAt,deedId,resultSnapshot)
            SELECT TOP (1) 1,itemId,3,'Saved owner','admin_grant',1,0,SYSUTCDATETIME(),
            'GRUK-SAVED',N'{"saved":"immutable"}' FROM auction_item ORDER BY itemId''')
        before = self.snapshot()
        snapshots = [self.table_snapshot(table) for table in ('auction_room', 'auction_participant', 'auction_award')]
        upgrade = MIGRATIONS[18]
        def fail(cursor):
            upgrade(cursor)
            raise RuntimeError('deed migration interrupted')
        with patch.dict(MIGRATIONS, {18: fail}), self.assertRaisesRegex(RuntimeError, 'deed migration'):
            setup_database(self.database)
        self.assertEqual(self.sql('SELECT MAX(version) FROM schema_version'), [(17,)])
        self.assertEqual(self.sql("SELECT OBJECT_ID('auction_deed_render')"), [(None,)])
        for _ in range(2):
            setup_database(self.database)
            self.assertEqual(self.snapshot(), before)
            for query, values in snapshots:
                self.assertEqual(self.sql(query), values)
            self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_deed_render'), [(0,)])
        self.sql('ALTER TABLE auction_deed_render DROP COLUMN errorCode')
        with self.assertRaises(Exception):
            setup_database(self.database)
        self.assertEqual(self.snapshot(), before)
