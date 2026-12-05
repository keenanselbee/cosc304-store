"""Public-demo boundaries for cart requests, checkout ownership and order history."""
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from app import app
from gruk.database.connection import get_connection
from gruk.routes import order
from support import DatabaseTest, Page, read_rows


class ShopSecurityTests(DatabaseTest):
    def setUp(self):
        super().setUp()
        self.product = self.create_product('secure cart', Decimal('3.25'))

    def test_anonymous_cannot_read_or_place_orders(self):
        with patch('gruk.routes.order.get_connection') as checkout_db, patch('gruk.routes.listorder.get_connection') as history_db:
            for path in ('/checkout', '/listorder'):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.location, '/login')
            self.assertEqual(self.client.post('/order', data={'customerId': self.customer_id}).status_code, 302)
            checkout_db.assert_not_called()
            history_db.assert_not_called()

    def test_cart_and_checkout_require_csrf_before_database_mutation(self):
        self.authenticate_session()
        self.client.get('/login')
        with patch('gruk.routes.addcart.get_connection') as cart_db, patch('gruk.routes.order.get_connection') as checkout_db:
            self.assertEqual(self.client.get('/addcart?id=1').status_code, 405)
            for path in ('/addcart', '/order'):
                for token in ('', 'invented'):
                    self.assertEqual(self.client.post(path, data={'id': self.product[0], 'csrf_token': token}).status_code, 403)
            cart_db.assert_not_called()
            checkout_db.assert_not_called()

    def test_cart_ignores_client_name_price_and_rejects_invalid_ids(self):
        response = self.post_form('/addcart', {'id': self.product[0], 'name': '<script>evil()</script>', 'price': '0'})
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as state:
            original = state['productList']
        item = original[str(self.product[0])]
        self.assertEqual(item['name'], self.product[1])
        self.assertEqual(Decimal(item['price']), self.product[2])
        for product_id, status in (('1 OR 1=1', 400), ('-1', 400), ('2147483648', 400), ('2147483647', 404)):
            self.assertEqual(self.post_form('/addcart', {'id': product_id}).status_code, status)
        with self.client.session_transaction() as state:
            self.assertEqual(state['productList'], original)

    def test_cart_quantity_limit_is_also_enforced_at_checkout(self):
        self.authenticate_session()
        self.post_form('/addcart', {'id': self.product[0]})
        with self.client.session_transaction() as state:
            cart = state['productList']
            cart[str(self.product[0])]['quantity'] = 99
            state['productList'] = cart
        self.assertEqual(self.post_form('/addcart', {'id': self.product[0]}).status_code, 400)
        with self.client.session_transaction() as state:
            cart = state['productList']
            self.assertEqual(cart[str(self.product[0])]['quantity'], 99)
            cart[str(self.product[0])]['quantity'] = 100
            state['productList'] = cart
        self.assertEqual(self.post_form('/order').status_code, 400)

    def test_regular_user_orders_are_private_and_admin_can_review_all(self):
        admin_id = self.customer_id
        admin_product = self.create_product('admin order only', Decimal('8.12'))
        self.create_order([(admin_product[0], 1, admin_product[2])])
        regular_id = self.create_customer()
        self.customer_id = regular_id
        self.create_order([(self.product[0], 2, self.product[2])])
        self.authenticate_session()
        for query in ('', f'?customerId={admin_id}', '?mine=0', '?isAdmin=1'):
            page = Page(self.client.get('/listorder' + query))
            self.assertIn(self.product[1], page.text)
            self.assertNotIn(admin_product[1], page.text)
        self.watch(order, 'ordersummary')
        count_before = len(self.order_ids)
        self.post_form('/addcart', {'id': self.product[0]})
        self.assertEqual(self.post_form('/order', {'customerId': admin_id}).status_code, 403)
        self.assertEqual(len(self.order_ids), count_before)
        # No submitted ID is necessary; SQL ownership comes from authentication.
        self.assertEqual(self.post_form('/order').status_code, 200)
        self.assertEqual(read_rows('SELECT customerId FROM ordersummary WHERE orderId=?', [self.order_ids[-1]]), [(regular_id,)])
        self.customer_id = admin_id
        self.authenticate_session()
        all_orders = Page(self.client.get('/listorder')).text
        self.assertIn(admin_product[1], all_orders)
        self.assertIn(self.product[1], all_orders)
        self.assertNotIn(self.product[1], Page(self.client.get('/listorder?mine=1')).text)

    def test_admin_other_customer_artwork_uses_public_images(self):
        admin_id = self.customer_id
        self.customer_id = self.create_customer()
        self.create_order([(self.product[0], 1, self.product[2])])
        self.customer_id = admin_id
        self.authenticate_session()
        path = 'images/products/almost-eternal-torch.png'
        data = (Path(app.static_folder) / path).read_bytes()
        for image_url, expected in [(path, '/static/' + path),
                                    (None, f'/displayImage?id={self.product[0]}')]:
            with self.subTest(source=expected):
                connection = get_connection()
                try:
                    connection.execute('UPDATE product SET productImageURL=?, productImage=? WHERE productId=?',
                                       image_url, data, self.product[0])
                    connection.commit()
                finally:
                    connection.close()
                page = Page(self.client.get('/listorder'))
                self.assertIn(expected, page.images)
                image = self.client.get(expected)
                self.assertEqual(image.status_code, 200)
                self.assertEqual(image.data, data)
                # Reviewing an order does not make its artwork an owned purchase.
                self.assertEqual(self.client.get(f'/loot/items/{self.product[0]}/image').status_code, 404)
                self.assertNotIn(expected, Page(self.client.get('/listorder?mine=1')).images)

    def test_order_pages_are_bounded_and_account_summary_remains_complete(self):
        self.customer_id = self.create_customer()
        for _ in range(26):
            self.create_order([(self.product[0], 1, self.product[2])])
        self.authenticate_session()
        first = Page(self.client.get('/listorder'))
        second = Page(self.client.get('/listorder?page=2'))
        self.assertEqual(first.text.count(self.product[1]), 25)
        self.assertEqual(second.text.count(self.product[1]), 1)
        self.assertIn('/listorder?page=2&mine=1', first.links)
        self.assertIn('/listorder?page=1&mine=1', second.links)
        self.assertNotIn('More orders', second.text)
        account = Page(self.client.get('/customer'))
        self.assertIn('Total Orders 26', account.text)
        self.assertIn('Total Spent 84.50', account.text)
        self.assertIn('/listorder?mine=1', account.links)
        for value in ('0', '-1', '10001', '1 OR 1=1', 'x' * 100):
            self.assertEqual(self.client.get('/listorder', query_string={'page': value}).status_code, 400)

    def test_security_headers_and_personal_pages_cannot_be_cached(self):
        response = self.client.get('/')
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertEqual(response.headers['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(response.headers['X-Frame-Options'], 'DENY')
        self.assertIn("script-src 'self';", response.headers['Content-Security-Policy'])
        self.assertIn("frame-ancestors 'none'", response.headers['Content-Security-Policy'])
