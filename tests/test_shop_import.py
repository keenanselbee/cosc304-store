"""Shop artwork imports must preserve saved purchases, prices and stock."""
from copy import deepcopy
import hashlib
from decimal import Decimal
from unittest.mock import patch

from gruk.database.connection import get_connection
from gruk.database.shop_catalogue import ACTIVE_ADDITIONS, import_catalogue, load_catalogue, load_pictures
from gruk.routes import order
from support import DatabaseTest, Page, TrackedConnection, read_rows


class ShopImportTests(DatabaseTest):
    def setUp(self):
        super().setUp()
        self.items = load_catalogue()
        self.pictures = load_pictures(self.items)

    def snapshot(self):
        def compact(row):
            return tuple(hashlib.sha256(value).hexdigest() if isinstance(value, bytes) else value for value in row)
        return {table: [compact(row) for row in read_rows('SELECT * FROM ' + table)]
                for table in ('product', 'category', 'ordersummary', 'orderproduct', 'productinventory', 'shipment', 'customer')}

    def test_import_is_repeatable_and_preserves_prices_history_and_stock(self):
        before = self.snapshot()
        connection = get_connection()
        try:
            connection.execute('UPDATE product SET productPrice=123 WHERE productId=13')
            connection.commit()
            for _ in range(2):
                import_catalogue(connection.cursor(), self.items, self.pictures)
                connection.commit()
            after = self.snapshot()
            for table in before.keys() - {'product'}:
                self.assertEqual(after[table], before[table], table)
            self.assertEqual(read_rows('SELECT productPrice FROM product WHERE productId=13')[0][0], 123)
            rows = read_rows('''SELECT p.productId, c.categoryName, p.productImageURL, p.productImage
                FROM product p JOIN category c ON p.categoryId=c.categoryId WHERE p.productId BETWEEN 9 AND 29''')
            for number, category, url, data in rows:
                self.assertTrue(url.startswith('images/products/'))
                self.assertEqual(category != 'Past Stock', number in ACTIVE_ADDITIONS)
                self.assertEqual(data is not None, number in ACTIVE_ADDITIONS)
        finally:
            connection.execute('UPDATE product SET productPrice=28 WHERE productId=13')
            connection.commit()
            connection.close()

    def test_mismatched_name_rejects_before_updates_and_mid_import_rolls_back(self):
        before = self.snapshot()
        wrong = deepcopy(self.items)
        wrong[0]['name'] = 'Unexpected renamed product'
        connection = get_connection()
        try:
            with self.assertRaises(ValueError):
                import_catalogue(connection.cursor(), wrong, self.pictures)
            connection.rollback()
        finally:
            connection.close()
        failed = TrackedConnection([], 'product', fail_sql='UPDATE product', fail_at=3)
        try:
            with self.assertRaises(RuntimeError):
                import_catalogue(failed.cursor(), self.items, self.pictures)
            failed.rollback()
        finally:
            failed.close()
        self.assertEqual(self.snapshot(), before)

    def test_missing_artwork_rejects_before_import(self):
        wrong = deepcopy(self.items)
        wrong[0]['image'] = 'images/products/missing-import-fixture.png'
        with self.assertRaises(FileNotFoundError):
            load_pictures(wrong)

    def test_five_categories_and_retired_direct_requests(self):
        active = {int(form['data']['id']) for form in Page(self.client.get('/listprod')).forms
                  if form['action'] == '/addcart'}
        self.assertEqual(active, set(range(1, 9)) | ACTIVE_ADDITIONS)
        for category in ('Adventuring Gear', 'Magic & Curios'):
            response = self.client.get('/listprod', query_string={'category': category})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(any(f['action'] == '/addcart' for f in Page(response).forms))
        for number in range(9, 30):
            page = Page(self.client.get(f'/product?id={number}'))
            forms = [f for f in page.forms if f['action'] == '/addcart']
            self.assertEqual(bool(forms), number in ACTIVE_ADDITIONS)
            if number not in ACTIVE_ADDITIONS:
                self.assertEqual(self.post_form('/addcart', {'id': number}).status_code, 400)
            else:
                self.assertEqual(self.post_form('/addcart', {'id': number}).status_code, 302)

    def test_new_categories_checkout_and_retired_old_cart(self):
        self.authenticate_session()
        self.watch(order, 'ordersummary')
        for number in (14, 24):
            self.assertEqual(self.post_form('/addcart', {'id': number}).status_code, 302)
        self.assertEqual(self.client.get('/checkout').status_code, 200)
        self.assertIn('Order complete', Page(self.post_form('/order')).text)
        self.assertEqual(len(self.order_ids), 1)
        self.assertEqual(read_rows('SELECT productId,price FROM orderproduct WHERE orderId=? ORDER BY productId',
                                  [self.order_ids[0]]), [(14, Decimal('9')), (24, Decimal('19'))])
        with self.client.session_transaction() as state:
            state['productList'] = {'9': {'id': '9', 'name': 'Old cart', 'price': '18', 'quantity': 1}}
        self.client.get('/checkout')
        self.assertIn('Product 9 was not found', Page(self.post_form('/order')).text)
        self.assertEqual(len(self.order_ids), 1)

    def test_retired_artwork_requires_a_real_owned_purchase(self):
        self.authenticate_session()
        self.assertEqual(self.client.get('/loot/items/11/image').status_code, 404)
        self.create_order([(11, 1, Decimal('2.34'))])
        response = self.client.get('/loot/items/11/image')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, 'image/png')
        self.assertIn('/loot/items/11/image', self.client.get('/listorder').get_data(as_text=True))
        self.customer_id = self.create_customer()
        self.authenticate_session()
        self.assertEqual(self.client.get('/loot/items/11/image').status_code, 404)
