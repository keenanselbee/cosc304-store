"""Setup/reset verification uses only disposable test_setup_* databases."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import hashlib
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
