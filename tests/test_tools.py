"""Tools authorization, safe GETs and session-scoped reset without destructive DB calls."""
import unittest
import re
from unittest.mock import Mock, patch
from app import app
from gruk.presentation import html_page
from support import DatabaseTest, read_rows


class ToolsTests(DatabaseTest):
    def test_public_demo_button_uses_auction_csrf_not_tools_form_token(self):
        backend = Mock()
        backend.demo_queue.return_value = dict(status='queued', can_queue=False)
        with patch.dict(app.config, AUCTION_BACKEND='sql'), patch.dict(app.extensions, auction_backend=backend):
            response = self.client.get('/login')
            token = re.search(r'id="demo-tools"[^>]+data-csrf="([^"]+)"', response.get_data(as_text=True)).group(1)
            with self.client.session_transaction() as saved:
                self.assertEqual(token, saved['csrf_token'])
                tools_token = saved['tools_csrf']
            self.assertNotEqual(token, tools_token)
            self.assertEqual(self.client.post('/auction/live/demo', json={'action':'queue'},
                headers={'X-CSRF-Token':tools_token}).status_code, 403)
            self.assertEqual(self.client.post('/auction/live/demo', json={'action':'queue'},
                headers={'X-CSRF-Token':token}).status_code, 200)
            backend.demo_queue.assert_called_once_with('queue', None)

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
        for path in ('/loaddata', '/ship?orderId=1'):
            for method in ('get', 'post'):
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
            state.update(auction_guest={'id': 'old', 'name': 'Visitor'}, auction_stage='accepted', auction_csrf='old', auction_count='dozens', productList={'1': {'quantity': 2}})
        response = self.client.post('/tools/reset-gruk', data={'csrf_token': 'tools-token'})
        self.assertEqual(response.status_code, 303)
        self.assertIn('gruk=reset', response.location)
        with self.client.session_transaction() as state:
            self.assertEqual(state['customer_id'], self.customer_id)
            self.assertEqual(state['productList'], {'1': {'quantity': 2}})
            self.assertFalse(any(key in state for key in ('auction_guest', 'auction_stage', 'auction_csrf', 'auction_count')))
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

    def test_guest_reset_requires_csrf_and_only_clears_own_dialogue(self):
        other = app.test_client()
        with other.session_transaction() as state:
            state['auction_guest'] = {'id': 'other', 'name': 'Other visitor'}
        self.client.get('/login')
        with self.client.session_transaction() as state:
            token = state['tools_csrf']
            state.update(auction_guest={'id': 'guest', 'name': 'Visitor', 'starting_ears': 50},
                         auction_stage='accepted', auction_count='dozens', auction_csrf='entry',
                         productList={'1': {'quantity': 2}})
        for supplied in ('', 'wrong', '\u00e9'):
            self.assertEqual(self.client.post('/tools/reset-gruk', data={'csrf_token': supplied}).status_code, 403)
        with self.client.session_transaction() as state:
            self.assertEqual(state['auction_guest']['id'], 'guest')
        self.assertEqual(self.client.post('/tools/reset-gruk', data={'csrf_token': token}).status_code, 303)
        with self.client.session_transaction() as state:
            self.assertFalse(any(key in state for key in ('auction_guest', 'auction_stage', 'auction_csrf', 'auction_count')))
            self.assertEqual(state['productList'], {'1': {'quantity': 2}})
            self.assertNotIn('customer_id', state)
        with other.session_transaction() as state:
            self.assertEqual(state['auction_guest']['id'], 'other')
        self.assertEqual(self.client.get('/auction').status_code, 302)
        self.assertEqual(self.client.get('/tools/reset-gruk').status_code, 405)
        self.reset_database.assert_not_called()

    def test_tools_visible_to_everyone_with_database_action_only_for_admin(self):
        with app.test_request_context('/'):
            page = html_page('Test', '')
            self.assertIn('id="tools-menu"', page)
            self.assertIn('js/tools.js', page)
            self.assertIn('Reset Gruk dialogue', page)
            self.assertNotIn('Database setup / reset', page)
            self.assertNotIn('Ship order 1', page)
            self.assertNotIn('Test shipment of order 3', page)
        with app.test_request_context('/'), patch('gruk.presentation.current_user', return_value={'username': 'grog', 'is_admin': False}):
            page = html_page('Test', '')
            self.assertIn('id="tools-menu"', page)
            self.assertNotIn('Database setup / reset', page)
        with app.test_request_context('/'):
            from flask import session
            session.update(customer_id=self.customer_id, auth_version=1)
            page = html_page('Test', '')
            self.assertIn('id="tools-menu"', page)
            self.assertIn('Database setup / reset', page)
            self.assertNotIn('Ship order 1', page)
            self.assertNotIn('Test shipment of order 3', page)
        with app.test_request_context('/'), patch.dict(app.config, ALLOW_DATABASE_RESET=False):
            session.update(customer_id=self.customer_id, auth_version=1)
            self.assertNotIn('Database setup / reset', html_page('Test', ''))
