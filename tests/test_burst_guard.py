"""Cheap flood rejection before SQL, without another service or database."""
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import patch
from flask import Flask
from gruk.security.limits import BurstGuard, configure_request_limits


class BurstGuardTests(unittest.TestCase):
    def test_concurrent_requests_obey_allowance_and_expire(self):
        guard = BurstGuard()
        with patch('gruk.security.limits.monotonic', return_value=100):
            with ThreadPoolExecutor(max_workers=8) as workers:
                results = list(workers.map(lambda _: guard.consume('one', 'network'), range(80)))
        self.assertEqual(results.count(0), 30)
        self.assertTrue(all(wait == 10 for wait in results if wait))
        with patch('gruk.security.limits.monotonic', return_value=110):
            self.assertEqual(guard.consume('one', 'network'), 0)

    def test_classroom_burst_passes_but_cookie_churn_hits_network_limit(self):
        guard = BurstGuard()
        with patch('gruk.security.limits.monotonic', return_value=100):
            for visitor in range(35):
                for _ in range(10):
                    self.assertEqual(guard.consume(str(visitor), 'classroom'), 0)
            # Even with a fresh cookie each time the IP has a finite allowance.
            for visitor in range(250):
                self.assertEqual(guard.consume('fresh-' + str(visitor), 'classroom'), 0)
            self.assertEqual(guard.consume('another', 'classroom'), 10)
            self.assertEqual(guard.consume('another', 'different-network'), 0)

    def test_counter_memory_stays_bounded(self):
        guard = BurstGuard()
        for number in range(5000):
            guard.consume(str(number), str(number))
        self.assertLessEqual(len(guard.buckets), 4096)

    def test_dynamic_reads_and_posts_reject_before_route_work_but_static_is_exempt(self):
        app = Flask('burst-test')
        app.config.update(SECRET_KEY='test-key', RATE_LIMIT_ENABLED=True)
        configure_request_limits(app)
        calls = []

        @app.route('/database', methods=['GET', 'POST'])
        def database():
            calls.append(1)
            return 'route reached'

        client = app.test_client()
        with patch('gruk.security.limits.monotonic', return_value=100), patch('gruk.security.limits.get_connection') as sql:
            for _ in range(30):
                self.assertEqual(client.get('/database').status_code, 200)
            for method in ('GET', 'HEAD', 'POST'):
                response = client.open('/database', method=method)
                self.assertEqual(response.status_code, 429)
                self.assertEqual(response.headers['Retry-After'], '10')
            response = client.post('/database', json={'action': 'start'})
            self.assertEqual(response.status_code, 429)
            self.assertIn('error', response.json)
            self.assertEqual(client.get('/static/missing.png').status_code, 404)
            self.assertEqual(len(calls), 30)
            sql.assert_not_called()
