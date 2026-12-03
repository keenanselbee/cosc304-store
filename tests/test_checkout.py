"""Cart, checkout and saved-order integration checks."""

import unittest
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.parse import urlparse

from app import app
from gruk.routes import order
from support import DatabaseTest, Page, read_rows


class CheckoutTests(DatabaseTest):
    def setUp(self):
        super().setUp()
        self.products = [self.create_product("A", Decimal("12.34")),
                         self.create_product("B", Decimal("7.89"))]
        self.authenticate_session()

    def add_product(self, product, **changes):
        product_id, name, price = product
        values = {"id": product_id, "name": name, "price": str(price)}
        values.update(changes)
        response = self.post_form("/addcart", values, follow_redirects=True)
        self.assertEqual(response.status_code, 200)

    def submit(self, **changes):
        return self.post_form("/order", {"customerId": str(self.customer_id), **changes})

    def cart(self):
        with self.client.session_transaction() as session:
            return session.get("productList", {})

    def assert_no_saved_orders(self):
        for order_id in self.order_ids:
            self.assertEqual(read_rows("SELECT orderId FROM ordersummary WHERE orderId = ?", [order_id]), [])
            self.assertEqual(read_rows("SELECT orderId FROM orderproduct WHERE orderId = ?", [order_id]), [])

    def test_search_blank_partial_and_no_matches(self):
        for term in ("", self.token, self.products[0][1]):
            with self.subTest(search=term):
                response = self.client.get("/listprod", query_string={"productName": term})
                self.assertEqual(response.status_code, 200)
                page = Page(response)
                actual = {int(form['data']['id']) for form in page.forms if form['action'] == '/addcart'}
                expected = {row[0] for row in read_rows(
                    "SELECT p.productId FROM product p JOIN category c ON p.categoryId = c.categoryId "
                    "WHERE p.productName LIKE ? AND c.categoryName IN ('Weapons', 'Armour', 'Potions', 'Adventuring Gear', 'Magic & Curios')", [f"%{term}%"])}
                self.assertEqual(actual, expected)
        for term in (self.token + "missing", "' OR 1=1 --"):
            response = self.client.get("/listprod", query_string={"productName": term})
            self.assertEqual(response.status_code, 200)
            self.assertFalse(any(form['action'] == '/addcart' for form in Page(response).forms))

    def test_repeated_additions_and_cart_totals(self):
        self.add_product(self.products[0])
        self.add_product(self.products[0])
        self.add_product(self.products[1])
        cart = self.cart()
        self.assertEqual(cart[str(self.products[0][0])]["quantity"], 2)
        self.assertEqual(cart[str(self.products[1][0])]["quantity"], 1)
        response = self.client.get("/showcart")
        self.assertEqual(response.status_code, 200)
        page = Page(response)
        for product_id, name, price in self.products:
            self.assertIn(name, page.text)
        self.assertIn("24.68", page.text)
        self.assertIn("32.57", page.text)
        self.assertIn("/checkout", page.links)

    def test_search_cart_checkout_and_saved_order(self):
        self.watch(order, "ordersummary")
        product_id, name, price = self.products[0]
        response = self.client.get("/listprod", query_string={"productName": name})
        form = next(form for form in Page(response).forms if form['action'] == '/addcart')
        self.assertEqual(form['method'], 'post')
        self.assertEqual(self.client.post(form['action'], data=form['data'], follow_redirects=True).status_code, 200)
        self.add_product(self.products[0])
        self.add_product(self.products[1])
        self.assertEqual(self.client.get("/checkout").status_code, 200)
        self.assertEqual(self.submit().status_code, 200)
        self.assertFalse(self.cart())
        self.assertTrue(self.connections[-1].committed)
        self.assertEqual(len(self.order_ids), 1)
        order_id = self.order_ids[0]
        self.assertEqual(read_rows("SELECT customerId, totalAmount FROM ordersummary WHERE orderId = ?",
                                   [order_id]), [(self.customer_id, Decimal("32.57"))])
        self.assertEqual(read_rows("SELECT shiptoAddress, shiptoCity, shiptoState, shiptoPostalCode, "
                                   "shiptoCountry FROM ordersummary WHERE orderId = ?", [order_id]),
                         read_rows("SELECT address, city, state, postalCode, country "
                                   "FROM customer WHERE customerId = ?", [self.customer_id]))
        self.assertEqual(read_rows("SELECT productId, quantity, price FROM orderproduct "
                                   "WHERE orderId = ? ORDER BY productId", [order_id]),
                         [(product_id, 2, price), (self.products[1][0], 1, self.products[1][2])])
        self.assertIn(str(order_id), Page(self.client.get("/listorder")).words)
        self.assertEqual(self.submit().status_code, 400)
        self.assertEqual(len(self.order_ids), 1)

    def test_concurrent_checkout_and_old_cookie_replay_save_one_order(self):
        self.add_product(self.products[0])
        with self.client.session_transaction() as state:
            original = dict(state)
        barrier = Barrier(2)

        def submit(concurrent=False):
            browser = app.test_client()
            with browser.session_transaction() as state:
                state.update(original)
            if concurrent:
                barrier.wait(timeout=10)
            return browser.post('/order', data={'csrf_token': original['csrf_token']})

        try:
            with ThreadPoolExecutor(max_workers=2) as workers:
                responses = list(workers.map(submit, [True, True]))
            self.assertEqual([r.status_code for r in responses], [200, 200])
            replay = submit()
            self.assertEqual(replay.status_code, 200)
            self.assertIn('already placed', Page(replay).text)
        finally:
            self.order_ids.extend(row[0] for row in read_rows(
                'SELECT orderId FROM ordersummary WHERE customerId=? AND checkoutKey=?',
                [self.customer_id, original['checkout_id']]))
        self.assertEqual(len(self.order_ids), 1)
        self.assertEqual(read_rows('SELECT quantity,price FROM orderproduct WHERE orderId=?',
                                  self.order_ids), [(1, self.products[0][2])])

    def test_new_purchase_of_same_product_gets_a_new_request(self):
        self.watch(order, 'ordersummary')
        for _ in range(2):
            self.add_product(self.products[0])
            self.assertEqual(self.submit().status_code, 200)
        keys = read_rows('SELECT checkoutKey FROM ordersummary WHERE customerId=?', [self.customer_id])
        self.assertEqual(len(set(keys)), 2)

    def test_older_cart_gets_request_id_when_checkout_is_opened(self):
        self.add_product(self.products[0])
        with self.client.session_transaction() as state:
            state.pop('checkout_id')
        self.assertEqual(self.submit().status_code, 400)
        self.assertEqual(self.client.get('/checkout').status_code, 200)
        self.watch(order, 'ordersummary')
        self.assertEqual(self.submit().status_code, 200)

    def test_order_history_uses_saved_prices(self):
        product_id, name, current_price = self.products[0]
        saved_price = Decimal("4.56")
        order_id = self.create_order([(product_id, 3, saved_price)])
        response = self.client.get("/listorder")
        self.assertEqual(response.status_code, 200)
        page = Page(response)
        customer_name = " ".join(read_rows("SELECT firstName, lastName FROM customer WHERE customerId = ?",
                                            [self.customer_id])[0])
        for value in (str(order_id), str(self.customer_id), customer_name, name, "3", "4.56", "13.68"):
            self.assertIn(value, page.text)
        self.assertNotEqual(saved_price, current_price)
        # check the saved unit price beside our unique product name
        start = page.text.index(name) + len(name)
        self.assertRegex(page.text[start:], r"^\s+3\s+\$?4\.56\s+\$?13\.68")

    def test_changed_price_requires_confirmation(self):
        self.watch(order, "ordersummary")
        self.add_product(self.products[0], price="0", name="<script>fake</script>")
        # Cart input cannot change prices; simulate a stale price from an earlier visit.
        with self.client.session_transaction() as session:
            cart = session['productList']
            next(iter(cart.values()))['price'] = '0'
            session['productList'] = cart
        response = self.submit(confirm="1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.order_ids, [])
        self.assertNotIn("<script>fake</script>", response.get_data(as_text=True))
        self.assertEqual(Decimal(next(iter(self.cart().values()))["price"]), self.products[0][2])
        self.assertEqual(self.submit().status_code, 200)
        self.assertEqual(len(self.order_ids), 1)

    def test_invalid_customer_preserves_cart(self):
        self.watch(order, "ordersummary")
        self.add_product(self.products[0])
        original = self.cart()
        for value in ("", "0", "-1", "1.5", "2147483648", "1 OR 1=1", "2147483647"):
            with self.subTest(customer=value):
                self.assertEqual(self.submit(customerId=value).status_code, 403)
                self.assertEqual(self.cart(), original)
                self.assertEqual(self.order_ids, [])

    def test_empty_cart_and_missing_product(self):
        self.watch(order, "ordersummary")
        self.assertEqual(self.submit().status_code, 400)
        self.assertEqual(self.post_form('/addcart', {'id': 2147483647}).status_code, 404)
        # A previously valid item may have been removed since it entered the cart.
        with self.client.session_transaction() as state:
            state['productList'] = {'2147483647': {'id': '2147483647', 'name': 'Missing product', 'price': '1.00', 'quantity': 1}}
        original = self.cart()
        self.assertEqual(self.submit().status_code, 400)
        self.assertEqual(self.cart(), original)
        self.assertEqual(self.order_ids, [])

    def test_invalid_cart_values_and_total_overflow(self):
        self.watch(order, "ordersummary")
        for field, value in (("quantity", 0), ("quantity", -1), ("quantity", 1.5), ("quantity", True),
                             ("price", "NaN"), ("price", "bad"), ("quantity", 2147483647)):
            with self.subTest(field=field, value=value):
                self.client = app.test_client()
                self.authenticate_session()
                self.add_product(self.products[0])
                with self.client.session_transaction() as session:
                    cart = session["productList"]
                    next(iter(cart.values()))[field] = value
                    session["productList"] = cart
                original = self.cart()
                self.assertEqual(self.submit().status_code, 400)
                self.assertEqual(self.cart(), original)
                self.assertEqual(self.order_ids, [])

    def test_second_item_failure_rolls_back(self):
        self.watch(order, "ordersummary", fail_sql="INSERT INTO orderproduct", fail_at=2)
        self.assert_failed_order_rolls_back()

    def test_commit_failure_rolls_back(self):
        self.watch(order, "ordersummary", fail_commit=True)
        self.assert_failed_order_rolls_back()

    def assert_failed_order_rolls_back(self):
        for product in self.products:
            self.add_product(product)
        original = self.cart()
        with self.client.session_transaction() as state:
            checkout_id = state['checkout_id']
        with self.assertLogs(app.logger, level="ERROR"):
            self.assertEqual(self.submit().status_code, 500)
        self.assertEqual(len(self.order_ids), 1)
        self.assertTrue(self.connections[-1].rolled_back)
        self.assertFalse(self.connections[-1].committed)
        self.assertEqual(self.cart(), original)
        with self.client.session_transaction() as state:
            self.assertEqual(state['checkout_id'], checkout_id)
        self.assert_no_saved_orders()


if __name__ == "__main__":
    unittest.main()
