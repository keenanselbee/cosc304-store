"""Real SQL counters, concurrent clients, expiry and endpoint rejection."""
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from app import app
from db import get_connection
from request_limits import consume, limit_key, require_limit
from support import DatabaseTest, read_rows


class RequestLimitTests(DatabaseTest):
    def setUp(self):
        super().setUp()
        self.keys = set()
        self.network = 'test-network-' + self.token
        self.client.environ_base['REMOTE_ADDR'] = self.network
        self.addCleanup(self.clear_counters)
        config = patch.dict(app.config, RATE_LIMIT_ENABLED=True)
        config.start()
        self.addCleanup(config.stop)

    def key(self, scope, identity):
        with app.app_context():
            key = limit_key(scope, identity)
        self.keys.add(key)
        return key

    def execute(self, query, parameters):
        connection = get_connection()
        try:
            connection.cursor().execute(query, parameters)
            connection.commit()
        finally:
            connection.close()

    def clear_counters(self):
        for key in self.keys:
            self.execute('DELETE FROM request_limit WHERE limitKey=?', [key])

    def test_concurrent_workers_share_exact_allowance(self):
        scope = 'test-concurrent-' + self.token
        key = self.key(scope, 'visitor')

        def attempt(_):
            # Each call uses its own SQL connection, as separate workers do.
            with app.app_context():
                return consume(scope, 'visitor', 5)

        with ThreadPoolExecutor(max_workers=8) as workers:
            results = list(workers.map(attempt, range(16)))
        self.assertEqual(results.count(0), 5)
        self.assertTrue(all(0 <= wait <= 60 for wait in results))
        self.assertEqual(read_rows('SELECT hits FROM request_limit WHERE limitKey=?', [key]), [(5,)])

    def test_expiry_reopens_window_and_old_rows_are_pruned(self):
        scope = 'test-expiry-' + self.token
        key = self.key(scope, 'visitor')
        old_key = self.key(scope, 'old-visitor')
        with app.app_context():
            self.assertEqual(consume(scope, 'visitor', 1), 0)
            self.assertGreater(consume(scope, 'visitor', 1), 0)
            consume(scope, 'old-visitor', 1)
        self.execute('UPDATE request_limit SET expiresAt=DATEADD(day,-2,SYSUTCDATETIME()) WHERE limitKey=?', [old_key])
        self.execute('UPDATE request_limit SET expiresAt=DATEADD(second,-1,SYSUTCDATETIME()) WHERE limitKey=?', [key])
        with app.app_context():
            self.assertEqual(consume(scope, 'visitor', 1), 0)
        self.assertEqual(read_rows('SELECT hits FROM request_limit WHERE limitKey=?', [key]), [(1,)])
        self.assertEqual(read_rows('SELECT hits FROM request_limit WHERE limitKey=?', [old_key]), [])

    def test_login_limit_survives_new_cookies_and_username_case(self):
        username = read_rows('SELECT userid FROM customer WHERE customerId=?', [self.customer_id])[0][0]
        self.key('login-network', self.network)
        self.key('login-visitor', username)
        for _ in range(10):
            self.assertEqual(self.post_login(username, 'wrong').status_code, 302)
        self.client = app.test_client()
        self.client.environ_base['REMOTE_ADDR'] = self.network
        response = self.post_login(username.upper(), self.password)
        self.assertEqual(response.status_code, 429)
        self.assertTrue(1 <= int(response.headers['Retry-After']) <= 60)
        with self.client.session_transaction() as state:
            self.assertNotIn('customer_id', state)

    def test_shared_classroom_ip_allows_distinct_logins(self):
        network_key = self.key('login-network', self.network)
        for number in range(35):
            identity = f'{self.token}-{number}'
            self.key('login-visitor', identity)
            with app.test_request_context('/validateLogin', method='POST', environ_base={'REMOTE_ADDR': self.network}):
                require_limit('login', identity=identity)
        self.assertEqual(read_rows('SELECT hits FROM request_limit WHERE limitKey=?', [network_key]), [(35,)])

    def test_entry_network_limit_cannot_be_bypassed_with_forwarded_headers(self):
        network_key = self.key('entry-network', self.network)
        token = 'entry-' + self.token
        self.key('entry-visitor', token)
        with self.client.session_transaction() as state:
            state['auction_csrf'] = token
        headers = {'X-CSRF-Token': token}
        self.assertEqual(self.client.post('/auction/entry', json={'action': 'start'}, headers=headers).status_code, 200)
        self.execute('UPDATE request_limit SET hits=600 WHERE limitKey=?', [network_key])
        headers.update({'X-Forwarded-For': '203.0.113.25', 'CF-Connecting-IP': '203.0.113.26'})
        response = self.client.post('/auction/entry', json={'action': 'elf', 'answer': 'no'}, headers=headers)
        self.assertEqual(response.status_code, 429)
        self.assertIn('error', response.json)
        with self.client.session_transaction() as state:
            self.assertEqual(state['auction_stage'], 'elf')

    def test_checkout_limit_rejects_before_order_work(self):
        self.authenticate_session()
        self.key('order-network', self.network)
        self.key('order-visitor', str(self.customer_id))
        with app.app_context():
            for _ in range(10):
                consume('order-visitor', str(self.customer_id), 10)
        with patch('routes.order.get_connection') as orders:
            self.assertEqual(self.post_form('/order').status_code, 429)
            orders.assert_not_called()

    def test_unavailable_counter_database_does_not_allow_mutation(self):
        self.authenticate_session()
        with patch('request_limits.get_connection', side_effect=RuntimeError('Unavailable')), \
                patch('routes.order.get_connection') as orders, self.assertLogs(app.logger, level='ERROR'):
            self.assertEqual(self.post_form('/order').status_code, 503)
            orders.assert_not_called()
