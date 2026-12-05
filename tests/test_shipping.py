"""ShippingTests: current route and data behavior."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from app import app
from gruk.routes import ship
from decimal import Decimal
from support import DatabaseTest, Page, read_rows


class ShippingTests(DatabaseTest):
    def shipment_order(self, second_stock=3):
        self.first = self.create_product("stock A", Decimal("2.00"), stock=4)
        self.second = self.create_product("stock B", Decimal("3.00"), stock=second_stock)
        self.ship_order_id = self.create_order([(self.first[0], 2, self.first[2]),
                                                (self.second[0], 1, self.second[2])])
        self.original_stock = self.stock()
        self.original_shipments = read_rows("SELECT * FROM shipment ORDER BY shipmentId")


    def stock(self):
        return read_rows("SELECT productId, quantity FROM productinventory "
                         "WHERE warehouseId = 1 AND productId IN (?, ?) ORDER BY productId",
                         [self.first[0], self.second[0]])


    def post_shipment(self, order_id):
        self.authenticate_session()
        with self.client.session_transaction() as session:
            session['tools_csrf'] = 'shipment-test-token'
        return self.client.post('/ship', data={'orderId': order_id, 'csrf_token': 'shipment-test-token'})


    def test_successful_shipment_commits_all_items(self):
        self.shipment_order()
        self.watch(ship, "shipment")
        response = self.post_shipment(self.ship_order_id)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.connections[-1].committed)
        self.assertEqual(self.stock(), [(self.first[0], 2), (self.second[0], 2)])
        self.assertEqual(len(self.shipment_ids), 1)
        self.assertEqual(read_rows("SELECT shipmentDesc, warehouseId FROM shipment WHERE shipmentId = ?",
                                   [self.shipment_ids[0]]), [(f"Order {self.ship_order_id}", 1)])


    def test_insufficient_second_item_rolls_back(self):
        self.shipment_order(second_stock=0)
        self.watch(ship, "shipment")
        self.assert_shipment_rollback(400)


    def test_repeated_shipment_does_not_deduct_stock_twice(self):
        self.shipment_order()
        self.watch(ship, "shipment")
        self.assertEqual(self.post_shipment(self.ship_order_id).status_code, 200)
        stock = self.stock()
        response = self.post_shipment(self.ship_order_id)
        self.assertEqual(response.status_code, 409)
        self.assertIn('already shipped', Page(response).text)
        self.assertEqual(self.stock(), stock)
        self.assertEqual(len(self.shipment_ids), 1)
        self.assertEqual(read_rows('SELECT orderId FROM shipment WHERE shipmentId=?',
                                  [self.shipment_ids[0]]), [(self.ship_order_id,)])


    def test_concurrent_shipments_create_only_one_shipment(self):
        self.shipment_order()
        barrier = Barrier(2)

        def submit(_):
            client = app.test_client()
            with client.session_transaction() as state:
                state.update(customer_id=self.customer_id, auth_version=1,
                             tools_csrf='concurrent-shipment')
            barrier.wait(timeout=10)
            return client.post('/ship', data={'orderId': self.ship_order_id,
                'csrf_token': 'concurrent-shipment'}).status_code

        try:
            with ThreadPoolExecutor(max_workers=2) as workers:
                statuses = list(workers.map(submit, range(2)))
        finally:
            self.shipment_ids.extend(row[0] for row in read_rows(
                'SELECT shipmentId FROM shipment WHERE orderId=?', [self.ship_order_id]))
        self.assertEqual(sorted(statuses), [200, 409])
        self.assertEqual(len(self.shipment_ids), 1)
        self.assertEqual(self.stock(), [(self.first[0], 2), (self.second[0], 2)])


    def test_second_update_error_rolls_back(self):
        self.shipment_order()
        self.watch(ship, "shipment", fail_sql="UPDATE productinventory", fail_at=2)
        with self.assertLogs(app.logger, level="ERROR"):
            self.assert_shipment_rollback(500)
        self.assertEqual(self.connections[-1].matches, 2)


    def test_failed_shipment_can_be_retried_after_stock_is_replenished(self):
        self.shipment_order(second_stock=0)
        self.watch(ship, "shipment")
        self.assert_shipment_rollback(400)
        from gruk.database.connection import get_connection
        connection = get_connection()
        try:
            connection.execute('UPDATE productinventory SET quantity=3 WHERE productId=? AND warehouseId=1',
                               self.second[0])
            connection.commit()
        finally:
            connection.close()
        self.assertEqual(self.post_shipment(self.ship_order_id).status_code, 200)
        self.assertEqual(len(read_rows('SELECT shipmentId FROM shipment WHERE orderId=?',
                                      [self.ship_order_id])), 1)
        self.assertEqual(self.stock(), [(self.first[0], 2), (self.second[0], 2)])


    def test_shipment_commit_error_rolls_back(self):
        self.shipment_order()
        self.watch(ship, "shipment", fail_commit=True)
        with self.assertLogs(app.logger, level="ERROR"):
            self.assert_shipment_rollback(500)


    def assert_shipment_rollback(self, status):
        response = self.post_shipment(self.ship_order_id)
        self.assertEqual(response.status_code, status)
        self.assertTrue(self.connections[-1].rolled_back)
        self.assertFalse(self.connections[-1].committed)
        self.assertEqual(len(self.shipment_ids), 1)
        self.assertEqual(self.stock(), self.original_stock)
        self.assertEqual(read_rows("SELECT * FROM shipment ORDER BY shipmentId"), self.original_shipments)


    def test_invalid_and_missing_shipment_orders(self):
        before = read_rows("SELECT * FROM shipment ORDER BY shipmentId")
        self.watch(ship, "shipment")
        for value in ("", "abc", "0", "-1", "1.5", "2147483648", "1 OR 1=1", "2147483647"):
            with self.subTest(order_id=value):
                self.assertEqual(self.post_shipment(value).status_code, 400)
        self.assertEqual(self.shipment_ids, [])
        self.assertEqual(read_rows("SELECT * FROM shipment ORDER BY shipmentId"), before)
