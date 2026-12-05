"""Real database authorization and session boundaries; configuration fails closed."""
import os
import unittest
from unittest.mock import patch

from flask import Flask
from werkzeug.security import generate_password_hash
from argon2 import PasswordHasher
from gruk.security.passwords import hash_password, verify_password, needs_rehash
from app import app
from gruk.database.connection import get_connection
from gruk.security.config import configure_security, DEVELOPMENT_SECRET
from support import DatabaseTest, read_rows


class AccountSecurityTests(DatabaseTest):
    def test_background_reads_cannot_reissue_a_stale_login_or_dialogue_cookie(self):
        self.login_client(self.create_customer())
        self.client.get('/')
        with self.client.session_transaction() as state:
            self.assertTrue(state.permanent)
            token = state['auction_csrf']
        # Model an asset request sent before the dialogue advances. A delayed
        # response must not restore that older signed session in the browser.
        background = app.test_client()
        background.set_cookie('session', self.client.get_cookie('session').value)
        start = self.client.post('/auction/entry', json={'action': 'start'},
                                 headers={'X-CSRF-Token': token})
        self.assertEqual(start.json['stage'], 'elf')
        self.assertTrue(start.headers.getlist('Set-Cookie'))
        for route in ('/static/js/auction-entry.js', '/customer'):
            response = background.get(route)
            self.assertEqual(response.status_code, 200)
            self.assertFalse(bool(response.headers.getlist('Set-Cookie')),
                             f'{route} reissued a stale session cookie')
        answer = self.client.post('/auction/entry', json={'action': 'elf', 'answer': 'no'},
                                  headers={'X-CSRF-Token': token})
        self.assertEqual(answer.json['stage'], 'count')

    def change_account(self, statement, parameters):
        connection = get_connection()
        try:
            connection.cursor().execute(statement, parameters)
            connection.commit()
        finally:
            connection.close()

    def test_password_is_hashed_and_valid_login_works(self):
        stored = read_rows('SELECT password FROM customer WHERE customerId=?', [self.customer_id])[0][0]
        self.assertNotEqual(stored, self.password)
        self.assertTrue(stored.startswith('$argon2id$v=19$m=65536,t=3,p=4$'))
        self.assertTrue(verify_password(stored, self.password))
        self.assertNotEqual(stored, hash_password(self.password))
        self.login_client()
        self.assertEqual(self.client.get('/admin').status_code, 200)

    def test_successful_scrypt_login_upgrades_without_changing_password(self):
        legacy = generate_password_hash(self.password, method='scrypt:32768:8:1')
        self.change_account('UPDATE customer SET password=? WHERE customerId=?', [legacy, self.customer_id])
        self.login_client()
        upgraded = read_rows('SELECT password FROM customer WHERE customerId=?', [self.customer_id])[0][0]
        self.assertTrue(upgraded.startswith('$argon2id$'))
        self.assertTrue(verify_password(upgraded, self.password))
        self.assertFalse(needs_rehash(upgraded))
        self.login_client()
        self.assertEqual(read_rows('SELECT password FROM customer WHERE customerId=?', [self.customer_id])[0][0], upgraded)

    def test_failed_or_disabled_login_does_not_upgrade_scrypt(self):
        legacy = generate_password_hash(self.password, method='scrypt:32768:8:1')
        self.change_account('UPDATE customer SET password=? WHERE customerId=?', [legacy, self.customer_id])
        username = read_rows('SELECT userid FROM customer WHERE customerId=?', [self.customer_id])[0][0]
        self.assertEqual(self.post_login(username, 'wrong').location, '/login')
        self.change_account('UPDATE customer SET isActive=0 WHERE customerId=?', [self.customer_id])
        self.assertEqual(self.post_login(username, self.password).location, '/login')
        self.assertEqual(read_rows('SELECT password FROM customer WHERE customerId=?', [self.customer_id])[0][0], legacy)
        with self.client.session_transaction() as state:
            self.assertNotIn('customer_id', state)

    def test_argon2_parameters_upgrade_on_successful_login(self):
        older = PasswordHasher(memory_cost=19456, time_cost=2, parallelism=1).hash(self.password)
        self.change_account('UPDATE customer SET password=? WHERE customerId=?', [older, self.customer_id])
        self.login_client()
        upgraded = read_rows('SELECT password FROM customer WHERE customerId=?', [self.customer_id])[0][0]
        self.assertNotEqual(upgraded, older)
        self.assertTrue(verify_password(upgraded, self.password))
        self.assertFalse(needs_rehash(upgraded))

    def test_malformed_hashes_reject_login_without_server_error(self):
        username = read_rows('SELECT userid FROM customer WHERE customerId=?', [self.customer_id])[0][0]
        for malformed in ('$argon2id$broken', 'scrypt:bad', 'plaintext-password'):
            self.change_account('UPDATE customer SET password=? WHERE customerId=?', [malformed, self.customer_id])
            self.assertEqual(self.post_login(username, self.password).location, '/login')
            with self.client.session_transaction() as state:
                self.assertNotIn('customer_id', state)

    def test_regular_account_cannot_admin_but_can_reset_own_gruk(self):
        regular_id = self.create_customer()
        self.login_client(regular_id)
        for path in ('/admin', '/ship?orderId=1', '/loaddata'):
            self.assertEqual(self.client.get(path).status_code, 403)
        with patch('gruk.routes.loaddata.setup_database') as reset, patch('gruk.routes.ship.get_connection') as ship:
            for path in ('/loaddata', '/ship'):
                self.assertEqual(self.client.post(path, data={'csrf_token': 'invented'}).status_code, 403)
            reset.assert_not_called()
            ship.assert_not_called()
        self.client.get('/')
        with self.client.session_transaction() as state:
            token = state['tools_csrf']
        self.assertEqual(self.client.post('/tools/reset-gruk', data={'csrf_token': token}).status_code, 303)
        page = self.client.get('/').get_data(as_text=True)
        self.assertIn('id="tools-menu"', page)
        self.assertNotIn('Database setup / reset', page)
        self.assertNotIn('href="/admin"', page)

    def test_stale_role_and_disabled_account_take_effect_immediately(self):
        self.login_client()
        self.assertEqual(self.client.get('/admin').status_code, 200)
        self.change_account('UPDATE customer SET isAdmin=0 WHERE customerId=?', [self.customer_id])
        self.assertEqual(self.client.get('/admin').status_code, 403)
        self.change_account('UPDATE customer SET isActive=0 WHERE customerId=?', [self.customer_id])
        self.assertEqual(self.client.get('/customer').status_code, 302)
        with self.client.session_transaction() as state:
            self.assertNotIn('customer_id', state)

    def test_revocation_version_invalidates_existing_cookie(self):
        self.login_client()
        self.change_account('UPDATE customer SET authVersion=authVersion+1 WHERE customerId=?', [self.customer_id])
        self.assertEqual(self.client.get('/admin').status_code, 302)
        self.login_client()
        self.assertEqual(self.client.get('/admin').status_code, 200)

    def test_username_or_role_cookie_fields_do_not_grant_access(self):
        with self.client.session_transaction() as state:
            state.update(authenticatedUser='gruk', isAdmin=True)
        self.assertEqual(self.client.get('/admin').status_code, 302)
        regular_id = self.create_customer()
        self.login_client(regular_id)
        with self.client.session_transaction() as state:
            state.update(authenticatedUser='gruk', isAdmin=True)
        self.assertEqual(self.client.get('/admin').status_code, 403)
        self.assertNotIn('Gruk Bargaintusk', self.client.get('/customer').get_data(as_text=True))

    def test_login_and_logout_require_csrf_and_rotate_tokens(self):
        self.client.get('/login')
        with self.client.session_transaction() as state:
            old_token = state['csrf_token']
            state.update(productList={'1': {'id': '1', 'name': 'Axe', 'price': 40, 'quantity': 1}},
                         auction_csrf='old-auction', tools_csrf='old-tools')
        with patch('gruk.routes.validate_login.get_connection') as connect:
            self.assertEqual(self.client.post('/validateLogin', data={'username': 'gruk', 'password': 'axe'}).status_code, 403)
            connect.assert_not_called()
        self.login_client()
        with self.client.session_transaction() as state:
            self.assertIn('productList', state)
            self.assertNotEqual(state.get('csrf_token'), old_token)
            self.assertNotEqual(state.get('tools_csrf'), 'old-tools')
            self.assertNotEqual(state.get('auction_csrf'), 'old-auction')
        self.assertEqual(self.client.get('/logout').status_code, 405)
        self.assertEqual(self.client.post('/logout', data={'csrf_token': old_token}).status_code, 403)
        self.client.get('/login')
        with self.client.session_transaction() as state:
            token = state['csrf_token']
        self.assertEqual(self.client.post('/logout', data={'csrf_token': token}).status_code, 302)
        with self.client.session_transaction() as state:
            self.assertNotIn('customer_id', state)
            self.assertNotIn('csrf_token', state)
            self.assertIn('productList', state)

    def test_auth_database_failure_never_grants_access(self):
        self.login_client()
        with patch('gruk.security.auth.get_connection', side_effect=RuntimeError('Unavailable')), self.assertLogs(app.logger, level='ERROR'):
            self.assertEqual(self.client.get('/admin').status_code, 503)

    def test_logout_only_signs_out_current_browser(self):
        self.login_client()
        other_browser = app.test_client()
        self.login_client(client=other_browser)
        self.client.get('/login')
        with self.client.session_transaction() as state:
            token = state['csrf_token']
        self.assertEqual(self.client.post('/logout', data={'csrf_token': token}).status_code, 302)
        self.assertEqual(self.client.get('/admin').status_code, 302)
        self.assertEqual(other_browser.get('/admin').status_code, 200)

    def test_failed_second_browser_login_does_not_sign_out_existing_host(self):
        username, _ = self.login_client()
        other_browser = app.test_client()
        self.assertEqual(self.post_login(username, 'wrong-password', other_browser).location, '/login')
        self.assertEqual(other_browser.get('/admin').status_code, 302)
        self.assertEqual(self.client.get('/admin').status_code, 200)

    def test_production_browser_reset_disabled_even_for_admin(self):
        self.login_client()
        with patch.dict(app.config, ALLOW_DATABASE_RESET=False), patch('gruk.routes.loaddata.setup_database') as reset:
            self.assertEqual(self.client.get('/loaddata').status_code, 404)
            self.client.get('/')
            with self.client.session_transaction() as state:
                token = state['tools_csrf']
            self.assertEqual(self.client.post('/loaddata', data={'csrf_token': token}).status_code, 404)
            reset.assert_not_called()


class SecurityConfigurationTests(unittest.TestCase):
    def test_production_requires_secret_and_host_allowlist(self):
        for variables in ({}, {'FLASK_SECRET_KEY': DEVELOPMENT_SECRET}, {'FLASK_SECRET_KEY': 'x' * 64}):
            with patch.dict(os.environ, {'APP_ENV': 'production', **variables}, clear=True):
                with self.assertRaises(ValueError):
                    configure_security(Flask('test'))
        with patch.dict(os.environ, {'APP_ENV': 'production', 'FLASK_SECRET_KEY': 'test-only-' * 8,
                                    'TRUSTED_HOSTS': 'gruk.bid'}, clear=True):
            configured = Flask('test')
            configure_security(configured)
            self.assertTrue(configured.config['SESSION_COOKIE_SECURE'])
            self.assertTrue(configured.config['SESSION_COOKIE_HTTPONLY'])
            self.assertEqual(configured.config['SESSION_COOKIE_SAMESITE'], 'Lax')
            self.assertFalse(configured.config['ALLOW_DATABASE_RESET'])

    def test_unknown_environment_is_rejected(self):
        with patch.dict(os.environ, APP_ENV='prodction'):
            with self.assertRaises(ValueError):
                configure_security(Flask('test'))

    def test_host_and_request_size_limits(self):
        client = app.test_client()
        self.assertEqual(client.get('/', headers={'Host': 'attacker.invalid'}).status_code, 400)
        with client.session_transaction() as state:
            state['auction_csrf'] = 'size-test'
        self.assertEqual(client.post('/auction/entry', json={'name': 'a' * 40000},
                                    headers={'X-CSRF-Token': 'size-test'}).status_code, 413)
