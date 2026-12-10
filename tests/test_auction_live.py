"""HTTP SQL boundaries with mocked account reads and an isolated Flask app."""
import unittest
from unittest.mock import Mock, patch

from flask import Flask

from gruk.auction.contracts import AuctionError
from gruk.auction import sql_backend
from gruk.routes import auction_live
from gruk.security.limits import configure_request_limits


class AuctionLiveTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.config.update(TESTING=True, SECRET_KEY='isolated-test-session',
                               PRODUCTION=False, AUCTION_BACKEND='sql', RATE_LIMIT_ENABLED=False)
        configure_request_limits(self.app)
        self.app.register_blueprint(auction_live.bp)
        self.backend = Mock()
        self.app.extensions['auction_backend'] = self.backend
        self.user = dict(id=12, username='Actual account', is_admin=False)
        self.user_patch = patch.object(auction_live, 'current_user', return_value=self.user)
        self.current_user = self.user_patch.start()
        self.addCleanup(self.user_patch.stop)
        self.client = self.app.test_client()
        with self.client.session_transaction() as saved:
            saved.update(csrf_token='isolated-csrf-token', customer_id=12, auth_version=1)
        self.headers = {'X-CSRF-Token': 'isolated-csrf-token'}

    def post(self, path, data, **kwargs):
        return self.client.post('/auction/live/' + path, json=data, headers=self.headers, **kwargs)

    def test_public_demo_only_exposes_queue_and_requires_csrf_and_limits(self):
        self.current_user.return_value = None
        self.backend.demo_queue.return_value = dict(status='queued', can_queue=False)
        self.assertEqual(self.client.get('/auction/live/demo').json, dict(status='queued', can_queue=False))
        self.assertEqual(self.client.post('/auction/live/demo', json={'action':'queue'}).status_code, 403)
        self.assertEqual(self.post('demo', {'action':'reset_room'}).status_code, 422)
        self.assertEqual(self.post('demo', {'action':'cancel','is_admin':True}).status_code, 401)
        self.backend.demo_queue.reset_mock()
        self.assertEqual(self.post('demo', {'action':'queue','actor_id':'customer:999'}).status_code, 200)
        self.backend.demo_queue.assert_called_once_with('queue', None)
        for _ in range(3):
            self.assertEqual(self.post('demo', {'action':'queue'}).status_code, 200)
        self.assertEqual(self.post('demo', {'action':'queue'}).status_code, 429)

    def test_public_demo_cancellation_still_requires_real_admin(self):
        self.assertEqual(self.post('demo', {'action':'cancel','is_admin':True}).status_code, 403)
        self.backend.demo_queue.assert_not_called()
        self.user['is_admin'] = True
        self.backend.demo_queue.return_value = dict(status='ready', can_queue=True)
        self.assertEqual(self.post('demo', {'action':'cancel'}).status_code, 200)
        self.assertEqual(self.backend.demo_queue.call_args.args[1]['id'], 'customer:12')

    def test_public_queue_allows_35_independent_browsers_on_shared_ip(self):
        self.app.config['RATE_LIMIT_ENABLED'] = True
        self.current_user.return_value = None
        self.backend.demo_queue.return_value = dict(status='queued', can_queue=False)
        for index in range(35):
            client = self.app.test_client()
            token = f'queue-csrf-{index}'
            with client.session_transaction() as saved:
                saved['csrf_token'] = token
            self.assertEqual(client.get('/auction/live/demo').status_code, 200)
            response = client.post('/auction/live/demo', json={'action':'queue'},
                                   headers={'X-CSRF-Token':token})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json, dict(status='queued', can_queue=False))
        self.current_user.assert_not_called()

    def test_rejected_bid_returns_minimum_without_accepting_higher_offer(self):
        self.backend.perform_action.side_effect = AuctionError('too_low', 'Bid too low.', 409, minimum=45)
        response = self.post('action', dict(action='bid', amount=40))
        self.assert_error(response, 409, 'too_low')
        self.assertEqual(response.json['minimum'], 45)
        self.backend.perform_action.assert_called_once()
        self.assertEqual(self.backend.perform_action.call_args.args[1]['amount'], 40)

    def assert_error(self, response, status, code):
        self.assertEqual(response.status_code, status)
        self.assertTrue(response.is_json)
        self.assertEqual(response.json['code'], code)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')

    def test_state_uses_signed_session_and_sql_checks_participation(self):
        with self.client.session_transaction() as saved:
            saved.pop('customer_id')
        self.assert_error(self.client.get('/auction/live/state'), 401, 'unauthenticated')
        self.backend.get_room_state.assert_not_called()
        self.current_user.return_value = None
        for route in ('winnings', 'winnings/1/image'):
            self.assert_error(self.client.get('/auction/live/' + route), 401, 'unauthenticated')
        with self.client.session_transaction() as saved:
            saved.update(customer_id=12, auth_version=1)
        self.backend.get_room_state.side_effect = AuctionError('not_joined', 'Join first.', 403)
        self.assert_error(self.client.get('/auction/live/state'), 403, 'not_joined')
        self.backend.get_room_state.assert_called_once_with(dict(id='customer:12', auth_version=1))

    def test_state_uses_server_identity_and_is_private(self):
        self.backend.get_room_state.return_value = dict(me={'balance': 40}, simulation=False)
        response = self.client.get('/auction/live/state?customer_id=999&is_admin=true')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json['simulation'])
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.backend.get_room_state.assert_called_once_with(dict(
            id='customer:12', auth_version=1))

    def test_posts_require_csrf_and_json_before_backend_mutation(self):
        for path in ('action', 'presence'):
            self.assert_error(self.client.post('/auction/live/' + path, json={}), 403, 'http_error')
            self.assert_error(self.client.post('/auction/live/' + path, json={},
                                               headers={'X-CSRF-Token': 'wrong'}), 403, 'http_error')
            response = self.client.post('/auction/live/' + path, data='not-json',
                                        content_type='application/json', headers=self.headers)
            self.assert_error(response, 400, 'invalid_input')
        self.backend.perform_action.assert_not_called()
        self.backend.update_presence.assert_not_called()

    def test_customer_cannot_forge_admin_role_or_another_actor(self):
        self.assert_error(self.post('action', dict(action='reset_room', is_admin=True,
                                                  actor_id='customer:99')), 403, 'forbidden')
        self.backend.perform_action.assert_not_called()
        self.backend.perform_action.return_value = dict(ok=True)
        payload = dict(action='bid', actor_id='customer:99', customer_id=99,
                       is_admin=True, balance=1000000, amount=5)
        response = self.post('action', payload)
        self.assertEqual(response.status_code, 200)
        authenticated, data = self.backend.perform_action.call_args.args
        self.assertEqual(authenticated['id'], 'customer:12')
        self.assertFalse(authenticated['is_admin'])
        self.assertNotIn('balance', authenticated)
        self.assertEqual(data, payload)

    def test_admin_action_uses_authenticated_admin(self):
        self.current_user.return_value = dict(self.user, is_admin=True)
        self.backend.perform_action.return_value = dict(ok=True)
        response = self.post('action', dict(action='pause'))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.backend.perform_action.call_args.args[0]['is_admin'])

    def test_store_host_controls_do_not_require_auction_presence_or_entry(self):
        self.current_user.return_value = dict(self.user, is_admin=True)
        self.backend.perform_action.return_value = dict(ok=True)
        self.assertEqual(self.post('action', dict(action='reset_room')).status_code, 200)
        actor = self.backend.perform_action.call_args.args[0]
        self.assertEqual(actor, dict(id='customer:12', name='Actual account', is_admin=True))
        self.backend.update_presence.assert_not_called()

    def test_scheduler_failure_returns_unavailable_without_stale_success(self):
        self.app.extensions['auction_scheduler_failed'] = True
        self.assert_error(self.client.get('/auction/live/state'), 503, 'unavailable')
        self.backend.get_room_state.assert_not_called()

    def test_presence_session_identity_rotates_and_ignores_client_session(self):
        self.backend.update_presence.return_value = dict(ok=True)
        payload = dict(tab_id='test-tab-0001', visible=True, generation=1, session_id='forged')
        self.assertEqual(self.post('presence', payload).status_code, 200)
        first = self.backend.update_presence.call_args.args[2]
        with self.client.session_transaction() as saved:
            saved['csrf_token'] = 'new-login-csrf'
        self.headers = {'X-CSRF-Token': 'new-login-csrf'}
        self.assertEqual(self.post('presence', payload).status_code, 200)
        second = self.backend.update_presence.call_args.args[2]
        self.assertNotEqual(first, second)
        self.assertEqual(len(first), 64)
        self.assertNotEqual(first, payload['session_id'])

    def test_throttle_returns_json_retry_header_before_account_reads(self):
        guard = Mock()
        guard.consume.side_effect = AuctionError('throttled', 'Please wait.', 429, 12)
        self.app.extensions['auction_action_guard'] = guard
        self.assert_error(self.post('action', dict(action='bid')), 429, 'throttled')
        self.assertEqual(self.post('presence', {}).headers['Retry-After'], '12')
        self.current_user.assert_not_called()
        self.backend.perform_action.assert_not_called()

    def test_global_guard_returns_json_for_get_polling_without_content_type(self):
        self.app.config['RATE_LIMIT_ENABLED'] = True
        guard = Mock()
        guard.consume.return_value = 8
        self.app.extensions['burst_guard'] = guard
        response = self.client.get('/auction/live/state')
        self.assertEqual(response.status_code, 429)
        self.assertTrue(response.is_json)
        self.assertIn('error', response.json)
        self.assertEqual(response.headers['Retry-After'], '8')
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.current_user.assert_not_called()
        self.backend.get_room_state.assert_not_called()

    def test_winnings_previews_only_owned_sold_items_and_checks_identity(self):
        self.backend.get_winnings.return_value = [dict(round_id=1, outcome='sold'),
                                                 dict(round_id=2, outcome='vanished')]
        response = self.client.get('/auction/live/winnings')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['winnings'][0]['image_url'],
                         '/auction/live/winnings/1/image')
        self.assertIsNone(response.json['winnings'][0]['download_url'])
        self.assertIsNone(response.json['winnings'][1]['image_url'])
        self.assertIsNone(response.json['winnings'][1]['download_url'])
        self.backend.owned_image.side_effect = AuctionError('not_owned', 'Not owned.', 404)
        with patch.object(auction_live, 'send_from_directory') as send:
            self.assert_error(self.client.get('/auction/live/winnings/1/image'), 404, 'not_owned')
            send.assert_not_called()
        self.assertEqual(self.backend.owned_image.call_args.args[0]['id'], 'customer:12')

    def test_preview_serves_only_the_saved_owned_artwork_inline(self):
        self.backend.owned_image.return_value = dict(image='saved/sword.png', slug='saved-sword')
        with patch.object(auction_live, 'send_from_directory', return_value=('saved artwork', 200)) as send:
            response = self.client.get('/auction/live/winnings/1/image?image=secret.txt')
        self.assertEqual(response.status_code, 200)
        send.assert_called_once_with(auction_live.STATIC, 'saved/sword.png', as_attachment=False,
                                     download_name='saved-sword.png')

    def test_unsupported_or_missing_backend_cannot_expose_auction(self):
        for config in (dict(PRODUCTION=True, AUCTION_BACKEND='rehearsal'),
                       dict(PRODUCTION=False, AUCTION_BACKEND='showcase'),
                       dict(PRODUCTION=True, AUCTION_BACKEND='showcase')):
            with self.subTest(config=config):
                self.app.config.update(config)
                for route in ('state', 'winnings', 'winnings/1/image'):
                    self.assert_error(self.client.get('/auction/live/' + route), 404, 'http_error')
                self.assert_error(self.post('action', dict(action='pause')), 404, 'http_error')
                self.assert_error(self.post('presence', {}), 404, 'http_error')
        self.app.config.update(PRODUCTION=False, AUCTION_BACKEND='sql')
        del self.app.extensions['auction_backend']
        self.assert_error(self.client.get('/auction/live/state'), 404, 'http_error')
        self.backend.get_room_state.assert_not_called()

    def test_backend_failure_has_json_error_and_no_simulation_fallback(self):
        self.app.extensions['auction_backend'] = sql_backend
        self.app.config['AUCTION_BACKEND'] = 'sql'
        with self.client.session_transaction() as saved:
            saved.update(customer_id=self.user['id'], auth_version=1)
        with patch.object(sql_backend, 'get_connection', side_effect=RuntimeError('offline')), \
                patch.object(self.app.logger, 'exception'):
            self.assert_error(self.client.get('/auction/live/state'), 503, 'unavailable')
            self.assert_error(self.post('action', dict(action='bid', request_id='offline-request')), 503, 'unavailable')
            self.assert_error(self.post('presence', dict(tab_id='offline-tab', visible=True)), 503, 'unavailable')
            self.assert_error(self.client.get('/auction/live/winnings'), 503, 'unavailable')
        self.backend.get_room_state.assert_not_called()

    def test_unexpected_backend_failure_does_not_leak_internal_details(self):
        self.backend.get_room_state.side_effect = RuntimeError('private SQL connection details')
        with patch.object(self.app.logger, 'exception'):
            response = self.client.get('/auction/live/state')
        self.assert_error(response, 503, 'unavailable')
        self.assertNotIn('private SQL', response.get_data(as_text=True))


class ActionGuardTests(unittest.TestCase):
    def test_browser_limit_and_expiry_are_independent_of_account_identity(self):
        guard = auction_live.ActionGuard()
        with patch.object(auction_live, 'monotonic', return_value=100):
            for _ in range(30):
                guard.consume('bid', 'browser-one', 'shared-classroom')
            with self.assertRaises(AuctionError) as caught:
                guard.consume('bid', 'browser-one', 'shared-classroom')
            self.assertEqual(caught.exception.status, 429)
            guard.consume('bid', 'browser-two', 'shared-classroom')
        with patch.object(auction_live, 'monotonic', return_value=160):
            guard.consume('bid', 'browser-one', 'shared-classroom')

    def test_shared_network_limit_and_memory_bound(self):
        guard = auction_live.ActionGuard()
        with patch.object(auction_live, 'monotonic', return_value=100):
            for index in range(4000):
                guard.consume('bid', f'browser-{index}', 'shared-classroom')
            with self.assertRaises(AuctionError) as caught:
                guard.consume('bid', 'fresh-browser', 'shared-classroom')
            self.assertEqual(caught.exception.code, 'throttled')
            for index in range(5000):
                guard.consume('presence', f'other-{index}', f'network-{index}')
            self.assertLessEqual(len(guard.buckets), 4096)


if __name__ == '__main__':
    unittest.main()
