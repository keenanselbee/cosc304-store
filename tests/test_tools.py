"""Tools authorization, safe GETs and session-scoped reset without destructive DB calls."""
import unittest
from unittest.mock import patch
from app import app
from gruk.presentation import html_page
from support import DatabaseTest, read_rows


class ToolsTests(DatabaseTest):
    def setUp(self):
        super().setUp()
        reset = patch('gruk.routes.loaddata.setup_database')
        self.reset_database = reset.start()
        self.addCleanup(reset.stop)

    def login(self):
        self.authenticate_session()
        with self.client.session_transaction() as state:
            state['tools_csrf'] = 'tools-token'

    def test_anonymous_tools_cannot_reach_database(self):
        for path in ('/loaddata', '/ship?orderId=1', '/tools/reset-gruk'):
            for method in ('get', 'post'):
                if path == '/tools/reset-gruk' and method == 'get':
                    continue
                with self.subTest(path=path, method=method), patch('gruk.routes.loaddata.get_connection') as reset_db, patch('gruk.routes.ship.get_connection') as ship_db:
                    response = getattr(self.client, method)(path)
                    self.assertEqual(response.status_code, 302)
                    self.assertIn('/login', response.location)
                    reset_db.assert_not_called()
                    ship_db.assert_not_called()
                    self.reset_database.assert_not_called()

    def test_post_requires_csrf_even_when_logged_in(self):
        self.login()
        for path in ('/loaddata', '/ship', '/tools/reset-gruk'):
            for token in ('', 'wrong', '\u00e9'):
                with self.subTest(path=path, token=token), patch('gruk.routes.loaddata.get_connection') as reset_db, patch('gruk.routes.ship.get_connection') as ship_db:
                    self.assertEqual(self.client.post(path, data={'csrf_token': token}).status_code, 403)
                    reset_db.assert_not_called()
                    ship_db.assert_not_called()
                    self.reset_database.assert_not_called()

    def test_reset_gruk_preserves_login_cart_and_other_data(self):
        self.login()
        with self.client.session_transaction() as state:
            state.update(auction_guest={'id': 'old', 'name': 'Visitor'}, auction_stage='accepted', auction_csrf='old', productList={'1': {'quantity': 2}})
        response = self.client.post('/tools/reset-gruk', data={'csrf_token': 'tools-token'})
        self.assertEqual(response.status_code, 303)
        self.assertIn('gruk=reset', response.location)
        with self.client.session_transaction() as state:
            self.assertEqual(state['customer_id'], self.customer_id)
            self.assertEqual(state['productList'], {'1': {'quantity': 2}})
            self.assertFalse(any(key in state for key in ('auction_guest', 'auction_stage', 'auction_csrf')))
        self.assertEqual(self.client.get('/auction').status_code, 302)
        self.assertEqual(self.client.get('/tools/reset-gruk').status_code, 405)

    def test_shipment_get_only_renders_confirmation(self):
        self.login()
        with patch('gruk.routes.ship.get_connection') as connect:
            response = self.client.get('/ship?orderId=1')
            self.assertEqual(response.status_code, 200)
            self.assertIn(b'Confirm shipment', response.data)
            self.assertIn(b'name="csrf_token"', response.data)
            connect.assert_not_called()

    def test_database_reset_form_has_token(self):
        self.login()
        with patch('gruk.routes.loaddata.get_counts', return_value=(1, 8, 3)):
            response = self.client.get('/loaddata')
            self.assertEqual(response.status_code, 200)
            self.assertIn(b'value="tools-token"', response.data)

    def test_tools_button_only_rendered_for_login(self):
        with app.test_request_context('/'):
            self.assertNotIn('id="tools-menu"', html_page('Test', ''))
        with app.test_request_context('/'):
            from flask import session
            session.update(customer_id=self.customer_id, auth_version=1)
            self.assertIn('id="tools-menu"', html_page('Test', ''))
