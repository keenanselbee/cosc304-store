"""Real SQL counters, concurrent clients, expiry and endpoint rejection."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import re
import pyodbc
from unittest.mock import patch
from flask import session
from werkzeug.exceptions import HTTPException

from app import app
from gruk.database.connection import get_connection
from gruk.security.limits import BurstGuard, consume, consume_limits, limit_key, require_limit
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
        guard = patch.dict(app.extensions, burst_guard=BurstGuard())
        guard.start()
        self.addCleanup(guard.stop)
        def tracked_consume(limits, seconds=60):
            for scope, identity, _ in limits:
                self.key(scope, identity)
            return consume_limits(limits, seconds)
        tracker = patch('gruk.security.limits.consume_limits', side_effect=tracked_consume)
        tracker.start()
        self.addCleanup(tracker.stop)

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

    def test_counter_admission_timeout_fails_closed_before_connecting(self):
        with patch('gruk.security.limits._counter_slots') as slots, \
                patch('gruk.security.limits.get_connection') as connect, \
                app.test_request_context('/auction/live/presence'):
            slots.acquire.return_value = False
            with self.assertRaises(HTTPException) as unavailable:
                require_limit('auction_presence')
            self.assertEqual(unavailable.exception.code, 503)
            connect.assert_not_called()
            slots.release.assert_not_called()

    def test_failed_connection_or_cleanup_cannot_leak_counter_admission(self):
        for fail_connect in (True, False):
            with self.subTest(fail_connect=fail_connect), app.app_context(), \
                    patch('gruk.security.limits._counter_slots') as slots, \
                    patch('gruk.security.limits.get_connection') as connect, \
                    patch('gruk.security.limits.close_connection') as close:
                slots.acquire.return_value = True
                if fail_connect:
                    connect.side_effect = RuntimeError('SQL unavailable')
                else:
                    close.side_effect = RuntimeError('Cleanup failed')
                with self.assertRaises(RuntimeError):
                    consume('admission-test', 'visitor', 1)
                slots.release.assert_called_once_with()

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

    def test_atomic_pairs_share_network_allowance_without_spending_it_on_browser_denial(self):
        visitor_scope, network_scope = 'pair-visitor-' + self.token, 'pair-network-' + self.token
        network_key = self.key(network_scope, self.network)
        for index in range(16):
            self.key(visitor_scope, str(index))
        def attempt(index):
            with app.app_context():
                return consume_limits([(visitor_scope, str(index), 1), (network_scope, self.network, 5)])
        with ThreadPoolExecutor(max_workers=8) as workers:
            result = list(workers.map(attempt, range(16)))
        self.assertEqual(result.count(0), 5)
        self.assertTrue(all(0 <= wait <= 60 for wait in result))
        self.assertEqual(read_rows('SELECT hits FROM request_limit WHERE limitKey=?', [network_key]), [(5,)])
        self.assertGreater(attempt(0), 0)
        self.assertEqual(read_rows('SELECT hits FROM request_limit WHERE limitKey=?', [network_key]), [(5,)])

    def test_second_counter_failure_rolls_back_the_pair(self):
        visitor_scope, network_scope = 'rollback-visitor-' + self.token, 'rollback-network-' + self.token
        visitor_key, network_key = self.key(visitor_scope, 'one'), self.key(network_scope, self.network)
        class Cursor:
            def __init__(self, cursor):
                self.cursor = cursor
            def close(self):
                self.cursor.close()
            def execute(self, sql, *args):
                if sql.startswith('SET NOCOUNT ON'):
                    marker = 'SET @resource='
                    second = sql.index(marker, sql.index(marker) + len(marker))
                    sql = sql[:second] + "THROW 51001, 'Injected second-counter failure', 1; " + sql[second:]
                return self.cursor.execute(sql, *args)
        class Connection:
            def __init__(self, **kwargs):
                self.connection = get_connection(**kwargs)
            def cursor(self):
                return Cursor(self.connection.cursor())
            def close(self):
                self.connection.close()
        with app.app_context(), patch('gruk.security.limits.get_connection', Connection), self.assertRaises(pyodbc.Error):
            consume_limits([(visitor_scope, 'one', 5), (network_scope, self.network, 5)])
        for key in (visitor_key, network_key):
            self.assertEqual(read_rows('SELECT hits FROM request_limit WHERE limitKey=?', [key]), [])

    def test_gallery_classmates_keep_browser_limits_without_exhausting_shared_ip(self):
        def request(visitor):
            with app.test_request_context('/auction/live/awards/1/deed.png',
                    environ_base={'REMOTE_ADDR': self.network}):
                session['rate_visitor'] = self.token + str(visitor)
                require_limit('auction_deed')
        for visitor in range(35):
            for _ in range(8):
                request(visitor)
        for _ in range(12):
            request('noisy')
        for _ in range(3):
            with self.assertRaises(HTTPException) as denied:
                request('noisy')
            self.assertEqual(denied.exception.get_response().status_code, 429)
        network_key = self.key('auction_deed-network', self.network)
        self.assertEqual(read_rows('SELECT hits FROM request_limit WHERE limitKey=?', [network_key]), [(292,)])
        request('another-browser')
        self.execute('UPDATE request_limit SET hits=1200 WHERE limitKey=?', [network_key])
        with self.assertRaises(HTTPException) as denied:
            request('fresh-cookie')
        self.assertEqual(denied.exception.get_response().status_code, 429)

    def test_preview_retries_do_not_spend_the_export_allowance(self):
        with app.test_request_context('/auction/live/awards/1/deed.webp',
                environ_base={'REMOTE_ADDR': self.network}):
            session['rate_visitor'] = self.token + '-gallery'
            for _ in range(16):
                require_limit('auction_deed_preview')
            for _ in range(12):
                require_limit('auction_deed')
            with self.assertRaises(HTTPException) as denied:
                require_limit('auction_deed')
            self.assertEqual(denied.exception.get_response().status_code, 429)
            require_limit('auction_deed_preview')
            key = self.key('auction_deed_preview-network', self.network)
            self.execute('UPDATE request_limit SET hits=6000 WHERE limitKey=?', [key])
            session['rate_visitor'] = self.token + '-fresh-gallery'
            with self.assertRaises(HTTPException) as denied:
                require_limit('auction_deed_preview')
            self.assertEqual(denied.exception.get_response().status_code, 429)

    def test_failed_logins_limit_one_browser_without_locking_other_users_out(self):
        username = read_rows('SELECT userid FROM customer WHERE customerId=?', [self.customer_id])[0][0]
        for _ in range(10):
            self.assertEqual(self.post_login(username, 'wrong').status_code, 302)
        response = self.post_login(username.upper(), self.password)
        self.assertEqual(response.status_code, 429)
        self.assertTrue(1 <= int(response.headers['Retry-After']) <= 60)
        with self.client.session_transaction() as state:
            self.assertNotIn('customer_id', state)
        # This rejection has not consumed another slot from the shared IP.
        network_key = self.key('login-network', self.network)
        self.assertEqual(read_rows('SELECT hits FROM request_limit WHERE limitKey=?', [network_key]), [(10,)])
        other = app.test_client()
        other.environ_base['REMOTE_ADDR'] = self.network
        self.assertEqual(self.post_login(username, self.password, other).location, '/')
        other.environ_base['REMOTE_ADDR'] = self.network + '-elsewhere'
        self.assertEqual(self.post_login(username, self.password, other).location, '/')

    def test_new_cookies_still_obey_network_login_limit(self):
        network_key = self.key('login-network', self.network)
        with app.app_context():
            consume('login-network', self.network, 120)
        self.execute('UPDATE request_limit SET hits=120 WHERE limitKey=?', [network_key])
        for _ in range(2):
            fresh = app.test_client()
            fresh.environ_base['REMOTE_ADDR'] = self.network
            with patch('gruk.routes.validate_login.verify_password') as verify:
                self.assertEqual(self.post_login('anything', 'wrong', fresh).status_code, 429)
                verify.assert_not_called()

    def test_35_classmates_can_share_one_regular_account_and_ip(self):
        self.execute('UPDATE customer SET isAdmin=0 WHERE customerId=?', [self.customer_id])
        username = read_rows('SELECT userid FROM customer WHERE customerId=?', [self.customer_id])[0][0]
        product_id, _, _ = self.create_product('classroom', Decimal('1.00'))
        def visit(number):
            browser = app.test_client()
            browser.environ_base['REMOTE_ADDR'] = self.network
            self.assertEqual(self.post_login(username, self.password, browser).location, '/')
            self.assertEqual(browser.get('/').status_code, 200)
            with browser.session_transaction() as state:
                csrf, entry_csrf = state['csrf_token'], state['auction_csrf']
                visitor = state['rate_visitor']
            self.assertEqual(browser.post('/addcart', data={'id': product_id, 'csrf_token': csrf}).status_code, 302)
            order = browser.post('/order', data={'csrf_token': csrf})
            self.assertEqual(order.status_code, 200)
            self.order_ids.append(int(re.search(r'Order (\d+) placed successfully', order.get_data(as_text=True))[1]))
            for choice in ({'action': 'start'}, {'action': 'elf', 'answer': 'no'},
                           {'action': 'count', 'answer': 'dozens'}):
                response = browser.post('/auction/entry', json=choice, headers={'X-CSRF-Token': entry_csrf})
                self.assertEqual(response.status_code, 200)
                if response.json['stage'] == 'accepted':
                    break
            self.assertEqual(response.json['stage'], 'accepted')
            self.assertEqual(browser.get('/admin').status_code, 403)
            return visitor
        with ThreadPoolExecutor(max_workers=8) as workers:
            visitors = set(workers.map(visit, range(35)))
        self.assertEqual(len(visitors), 35)
        network_key = self.key('login-network', self.network)
        # A slow CI machine can cross a minute boundary during the full walkthrough.
        hits = read_rows('SELECT hits FROM request_limit WHERE limitKey=?', [network_key])[0][0]
        self.assertTrue(1 <= hits <= 35)
        self.assertEqual(read_rows('SELECT COUNT(*) FROM ordersummary WHERE customerId=?', [self.customer_id]), [(35,)])

    def test_login_and_logout_preserve_browser_allowance(self):
        self.client.get('/login')
        with self.client.session_transaction() as state:
            visitor = state['rate_visitor']
        self.login_client()
        self.assertEqual(self.post_form('/logout').status_code, 302)
        with self.client.session_transaction() as state:
            self.assertEqual(state['rate_visitor'], visitor)

    def test_35_classmates_register_enter_and_reconnect_on_one_ip(self):
        def visit(number):
            browser = app.test_client()
            browser.environ_base['REMOTE_ADDR'] = self.network
            browser.get('/register')
            with browser.session_transaction() as state:
                csrf = state['csrf_token']
            username = f'Crowd {self.token} {number}'
            response = browser.post('/register',data={'username':username,'password':'club','csrf_token':csrf})
            self.assertEqual(response.status_code,303,response.text)
            with browser.session_transaction() as state:
                customer_id=state['customer_id']
                self.customer_ids.append(customer_id)
            browser.get('/')
            with browser.session_transaction() as state:
                csrf=state['auction_csrf']
            for choice in ({'action':'start'},{'action':'elf','answer':'no'},{'action':'count','answer':'hundreds'}):
                response=browser.post('/auction/entry',json=choice,headers={'X-CSRF-Token':csrf})
                self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json['name'],username)
            amount=response.json['starting_ears']
            self.assertEqual(browser.get('/auction').status_code,200)
            self.assertEqual(browser.get('/admin').status_code,403)
            reconnect=app.test_client()
            reconnect.environ_base['REMOTE_ADDR']=self.network
            self.assertEqual(self.post_login(username,'club',reconnect).status_code,302)
            self.assertEqual(reconnect.get('/auction').status_code,200)
            self.assertEqual(read_rows('SELECT startingEars FROM auction_participant WHERE customerId=?',[customer_id]),[(amount,)])
            return customer_id
        with ThreadPoolExecutor(max_workers=8) as pool:
            identities=set(pool.map(visit,range(35)))
        self.assertEqual(len(identities),35)
        # One noisy browser cannot lock the presenter out.
        for _ in range(10):
            self.post_login('gruk','wrong')
        other=app.test_client()
        other.environ_base['REMOTE_ADDR']=self.network
        self.login_client(client=other)
        self.assertEqual(other.get('/admin').status_code,200)

    def test_entry_network_limit_cannot_be_bypassed_with_forwarded_headers(self):
        network_key = self.key('entry-network', self.network)
        token = 'entry-' + self.token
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
        self.client.get('/login')
        with self.client.session_transaction() as state:
            visitor = state['rate_visitor']
        self.key('order-visitor', visitor)
        with app.app_context():
            for _ in range(10):
                consume('order-visitor', visitor, 10)
        with patch('gruk.routes.order.get_connection') as orders:
            self.assertEqual(self.post_form('/order').status_code, 429)
            orders.assert_not_called()

    def test_unavailable_counter_database_does_not_allow_mutation(self):
        self.authenticate_session()
        with patch('gruk.security.limits.get_connection', side_effect=RuntimeError('Unavailable')), \
                patch('gruk.routes.order.get_connection') as orders, self.assertLogs(app.logger, level='ERROR'):
            self.assertEqual(self.post_form('/order').status_code, 503)
            orders.assert_not_called()
