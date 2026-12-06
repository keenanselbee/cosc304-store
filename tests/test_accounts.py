"""AccountPageTests: current route and data behavior."""
import os
import re
from collections import defaultdict
from unittest.mock import patch
from urllib.parse import urlparse
from gruk.routes import admin, customer
from decimal import Decimal
from support import DatabaseTest, Page, read_rows


class AccountPageTests(DatabaseTest):
    def test_gruk_display_capitalization_preserves_login_identity(self):
        self.post_login('gruk', os.environ['GRUK_PASSWORD'])
        self.assertIn('Signed in as Gruk', Page(self.client.get('/')).text)
        with self.client.session_transaction() as session:
            self.assertEqual(session['authenticatedUser'], 'gruk')

    def test_login_logout_preserve_cart(self):
        cart = {"1": {"id": "1", "name": "test item", "price": 2, "quantity": 3}}
        with self.client.session_transaction() as session:
            session["productList"] = cart
            session["loginMessage"] = "old message"
        username, password = self.login_client()
        with self.client.session_transaction() as session:
            self.assertEqual(session["authenticatedUser"], username)
            self.assertEqual(session["productList"], cart)
            self.assertNotIn("loginMessage", session)
            self.assertNotIn("password", session)
        self.assertIn(username, Page(self.client.get("/")).text)
        self.client.get('/login')
        with self.client.session_transaction() as state:
            token = state['csrf_token']
        self.client.post('/logout', data={'csrf_token': token})
        with self.client.session_transaction() as session:
            self.assertNotIn("authenticatedUser", session)
            self.assertEqual(session["productList"], cart)
        for path in ("/customer", "/admin"):
            self.assertEqual(urlparse(self.client.get(path).location).path, "/login")


    def test_invalid_and_injection_logins_clear_identity(self):
        username, password = self.login_client()
        for user, secret in ((username, "wrong_92831"), ("", password), (username, ""),
                             ("' OR 1=1 --", "x"), (username, "' OR 1=1 --")):
            with self.subTest(username=user):
                with self.client.session_transaction() as session:
                    session["authenticatedUser"] = username
                response = self.post_login(user, secret)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(urlparse(response.location).path, "/login")
                with self.client.session_transaction() as session:
                    self.assertNotIn("authenticatedUser", session)
                    self.assertTrue(session.get("loginMessage"))


    def test_protected_routes_check_login_before_query(self):
        for module, path in ((customer, "/customer"), (admin, "/admin")):
            with patch.object(module, "get_connection") as connect:
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(urlparse(response.location).path, "/login")
                connect.assert_not_called()


    def test_customer_details_ignore_url_identity(self):
        username, password = self.login_client()
        response = self.client.get("/customer")
        self.assertEqual(response.status_code, 200)
        text = Page(response).text
        values = read_rows("SELECT firstName, lastName, email, phonenum, address, city, state, "
                           "postalCode, country, userid FROM customer WHERE customerId = ?", [self.customer_id])[0]
        for value in values:
            if value:
                self.assertIn(" ".join(value.split()), text)
        self.assertNotIn(password, text)
        for args in ({"customerId": 2147483647}, {"id": 2147483647}, {"userid": "another user"}):
            self.assertEqual(Page(self.client.get("/customer", query_string=args)).text, text)
        with self.client.session_transaction() as session:
            session['customer_id'] = 2147483647
        self.assertEqual(self.client.get("/customer").status_code, 302)


    def test_daily_sales_group_by_date_and_sort(self):
        product_id, name, price = self.create_product("sales", Decimal("2.34"))
        for date, quantity in (("2001-02-04 09:00:00", 3), ("2001-02-03 10:00:00", 1),
                               ("2001-02-03 17:00:00", 2)):
            self.create_order([(product_id, quantity, price)], date)
        totals = defaultdict(lambda: Decimal("0"))
        for timestamp, amount in read_rows("SELECT orderDate, totalAmount FROM ordersummary"):
            totals[timestamp.date()] += amount
        self.login_client()
        response = self.client.get("/admin")
        self.assertEqual(response.status_code, 200)
        text = Page(response).text
        positions = []
        for day, total in sorted(totals.items()):
            self.assertEqual(text.count(str(day)), 1)
            self.assertRegex(text, re.escape(str(day)) + r"\s+" + re.escape(f"{total:.2f}".removesuffix(".00")) + r"(?:\s|$)")
            positions.append(text.index(str(day)))
        self.assertEqual(positions, sorted(positions))
