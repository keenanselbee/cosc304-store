"""Configuration checks without connecting to public infrastructure."""
import os
import unittest
from unittest.mock import MagicMock, patch
from flask import Flask, request
from gruk.security.config import configure_security
from gruk.deployment import secret, check_production, prepare_production
from gruk.database.setup import VERSION
from gruk.security.passwords import hash_password


class DeploymentConfigurationTests(unittest.TestCase):
    def test_admin_password_minimum_is_ten_before_database_setup(self):
        with patch.dict(os.environ, {'APP_ENV': 'production',
                                    'DB_PASSWORD': 'test-database-password-long-enough',
                                    'DB_APP_PASSWORD': 'test-app-password-long-enough',
                                    'GRUK_PASSWORD': 'short-key'}, clear=True), \
                patch('gruk.deployment.setup_database', side_effect=RuntimeError('stop before SQL')) as setup:
            with self.assertRaisesRegex(ValueError, 'GRUK_PASSWORD'):
                prepare_production()
            setup.assert_not_called()
            os.environ['GRUK_PASSWORD'] = 'demo-admin'
            with self.assertRaisesRegex(RuntimeError, 'stop before SQL'):
                prepare_production()
            setup.assert_called_once()

    def test_startup_rejects_active_shared_grog(self):
        good = (hash_password('ale'), False, False)
        connection = MagicMock()
        cursor = connection.cursor.return_value
        gruk_hash = hash_password('private-gruk-test-password')
        with patch.dict(os.environ, {'APP_ENV': 'production', 'DB_USER': 'gruk_app',
                                    'DB_PASSWORD': 'test-database-password-long-enough',
                                    'FLASK_SECRET_KEY': 'test-secret-' * 4, 'TRUSTED_HOSTS': 'gruk.test'}, clear=True), \
                patch('gruk.deployment.get_connection', return_value=connection):
            for grog in ([good], [], [good, good], [(good[0], True, True)],
                         [(good[0], False, False)], [(hash_password('wrong'), False, True)]):
                def query(sql):
                    if 'MAX(version)' in sql:
                        return MagicMock(fetchone=lambda: (VERSION,))
                    if 'IS_SRVROLEMEMBER' in sql:
                        return MagicMock(fetchone=lambda: (0, 0))
                    if 'SELECT userid,password' in sql:
                        return [('gruk', gruk_hash)]
                    if "WHERE userid='grog'" in sql:
                        return grog
                    return MagicMock(fetchone=lambda: None)
                cursor.execute.side_effect = query
                if not any(row[1] or row[2] for row in grog):
                    check_production()
                else:
                    with self.assertRaisesRegex(ValueError, 'shared Grog'):
                        check_production()

    def test_tunnel_requires_valid_client_ip_https_and_expected_host(self):
        with patch.dict(os.environ, {'APP_ENV': 'production', 'TRUST_CLOUDFLARE_TUNNEL': '1',
                                    'FLASK_SECRET_KEY': 'test-secret-' * 4, 'TRUSTED_HOSTS': 'gruk.bid'}, clear=True):
            app = Flask('tunnel-test')
            configure_security(app)
        @app.get('/')
        def probe():
            return {'ip': request.remote_addr, 'scheme': request.scheme}
        client = app.test_client()
        headers = {'Host': 'gruk.bid', 'CF-Connecting-IP': '192.0.2.30', 'X-Forwarded-Proto': 'https',
                   'X-Forwarded-For': 'attacker-controlled', 'X-Forwarded-Host': 'evil.invalid'}
        response = client.get('/', headers=headers)
        self.assertEqual(response.json, {'ip': '192.0.2.30', 'scheme': 'https'})
        for changed in ({'CF-Connecting-IP': ''}, {'CF-Connecting-IP': 'invalid'},
                        {'X-Forwarded-Proto': 'http'}, {'Host': 'evil.invalid'}):
            self.assertEqual(client.get('/', headers={**headers, **changed}).status_code, 400)

    def test_tunnel_trust_is_not_enabled_for_local_development(self):
        with patch.dict(os.environ, {'APP_ENV': 'development', 'TRUST_CLOUDFLARE_TUNNEL': '1'}, clear=True):
            with self.assertRaises(ValueError):
                configure_security(Flask('test'))

    def test_production_rejects_missing_short_and_example_secrets(self):
        for value in ('', 'axe', 'replace-with-a-strong-SQL-admin-password'):
            with patch.dict(os.environ, DB_PASSWORD=value):
                with self.assertRaises(ValueError):
                    secret('DB_PASSWORD')
