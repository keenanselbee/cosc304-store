"""Host gifts and explicit award/round ownership on disposable SQL."""
from concurrent.futures import ThreadPoolExecutor
import os
import secrets
import unittest
from uuid import uuid4

from auction_sql_fixture import SqlFixture
from auction_process import AuctionServer, HttpSession
from gruk.auction import sql_backend as backend
from gruk.auction.contracts import AuctionError
from gruk.database.connection import get_connection
from gruk.database.auction_catalogue import import_catalogue, load_catalogue
from gruk.security.passwords import hash_password


class SqlGiftTests(unittest.TestCase):
    def setUp(self):
        self.fixture = SqlFixture(os.getenv('DB_NAME', ''))
        self.addCleanup(self.fixture.close)
        self.core = self.fixture.core
        self.host, self.alice = self.core.admin, self.core.alice

    def gift(self, slug='thundergrumble', **fields):
        payload = self.core.payload('grant_item', slug=slug, **fields)
        return payload, backend.perform_action(self.host, payload)['award']

    def test_concurrent_gift_preserves_live_lot_funds_and_original_receipt(self):
        round_id = self.core.open_round()
        self.core.bid(self.alice, 15, round_id)
        before = self.fixture.snapshot()
        state = backend.get_room_state(self.alice)
        payload = self.core.payload('grant_item', slug='wabbajack', winner_id=self.alice['id'], charge=999)
        with ThreadPoolExecutor(max_workers=4) as workers:
            replies = list(workers.map(lambda _: backend.perform_action(dict(self.host, name='Forged name', is_admin=False), payload), range(4)))
        award = replies[0]['award']
        self.assertTrue(all(reply['award'] == award for reply in replies))
        self.assertEqual((award['round_id'], award['winner_id'], award['winner_name'], award['charge']),
                         (None, self.host['id'], self.host['name'], 0))
        after = self.fixture.snapshot()
        for key in ('balances', 'bids', 'results', 'adjustments', 'generation', 'active_round_count'):
            self.assertEqual(before[key], after[key])
        current = backend.get_room_state(self.alice)
        for key in ('round', 'phase', 'deadline', 'paused', 'stage_clutter'):
            self.assertEqual(current[key], state[key])
        self.core.assert_error('request_conflict', backend.perform_action, self.host, dict(payload, slug='thundergrumble'))
        self.assertEqual(backend.owned_award(self.host, award['award_id'], require_deed=True), award)
        self.core.assert_error('not_owned', backend.owned_award, self.alice, award['award_id'])
        backend.perform_action(self.host, self.core.payload('pause'))
        backend.perform_action(self.host, self.core.payload('reset_room'))
        self.core.close_bidding()
        backend.tick()
        self.core.finish_result()
        self.assertEqual(backend.perform_action(self.host, payload)['award'], award)
        self.assertEqual(len(backend.get_winnings(self.host)), 1)

    def test_failed_receipt_insert_rolls_back_award_and_retry_creates_one(self):
        payload = self.core.payload('grant_item', slug='thundergrumble')
        before = self.core.snapshot()
        with self.fixture.fail_statement('INSERT INTO auction_request_receipt'):
            with self.assertRaisesRegex(RuntimeError, 'Injected SQL'):
                backend.perform_action(self.host, payload)
        self.assertEqual(self.core.snapshot(), before)
        award = backend.perform_action(self.host, payload)['award']
        self.assertEqual(backend.perform_action(self.host, payload)['award'], award)
        self.assertEqual(self.core.sql('SELECT COUNT(*) FROM auction_award WHERE eventId=?', self.core.event), [(1,)])

    def test_saved_ownership_does_not_wait_for_room_and_rechecks_active_account(self):
        _, award = self.gift()
        # Keep the executor outside the transaction so a regression releases
        # its lock before waiting for the timed-out worker to shut down.
        with ThreadPoolExecutor(max_workers=1) as workers:
            with backend.transaction(True):
                result = workers.submit(backend.owned_award, self.host, award['award_id']).result(timeout=2)
                self.assertEqual(result, award)
        self.core.assert_error('not_owned', backend.owned_award, self.alice, award['award_id'])
        self.core.sql('UPDATE customer SET isActive=0 WHERE customerId=?', int(self.host['id'].split(':')[1]))
        self.core.assert_error('unauthenticated', backend.owned_award, self.host, award['award_id'])
        for identity in ('customer:0', 'customer:2147483648', 'npc:1'):
            self.core.assert_error('unauthenticated', backend.owned_award, dict(id=identity), award['award_id'])

    def test_gift_uses_saved_catalogue_and_sql_name_after_edits(self):
        payload, award = self.gift()
        changed = load_catalogue()
        changed[0]['name'] = 'Changed catalogue name'
        changed[0]['deed']['title'] = 'Changed deed title'
        connection = get_connection()
        try:
            import_catalogue(connection.cursor(), changed, self.core.event)
            connection.commit()
            self.core.sql('UPDATE customer SET userid=? WHERE customerId=?',
                          'Renamed' + uuid4().hex[:12], int(self.host['id'].split(':')[1]))
            self.assertEqual(backend.get_winnings(self.host), [award])
            self.assertEqual(backend.perform_action(self.host, payload)['award'], award)
            self.assertEqual(backend.owned_award(self.host, award['award_id'], require_deed=True), award)
        finally:
            import_catalogue(connection.cursor(), load_catalogue(), self.core.original)
            connection.commit()
            connection.close()

    def test_gift_rejects_forged_roles_disabled_items_and_unjoined_host(self):
        payload = self.core.payload('grant_item', slug='thundergrumble')
        self.core.assert_error('forbidden', backend.perform_action, dict(self.alice, is_admin=True), payload)
        for slug in (False, None, '../file', 'x' * 65, 'unknown-item', 'unobtainium'):
            before = self.core.snapshot()
            with self.assertRaises(AuctionError):
                backend.perform_action(self.host, dict(payload, slug=slug))
            self.assertEqual(self.core.snapshot(), before)
        self.core.sql('''UPDATE q SET isEnabled=0 FROM auction_event_item q JOIN auction_item i ON i.itemId=q.itemId
            WHERE q.eventId=? AND i.slug='thundergrumble' ''', self.core.event)
        self.core.assert_error('invalid_item', backend.perform_action, self.host, payload)
        self.core.sql('DELETE FROM auction_participant WHERE eventId=? AND customerId=?',
                      self.core.event, int(self.host['id'].split(':')[1]))
        before = self.core.snapshot()
        self.core.assert_error('not_joined', backend.perform_action, self.host, payload)
        self.assertEqual(self.core.snapshot(), before)

    def test_equal_award_and_round_numbers_never_cross_ownership(self):
        _, gift = self.gift('wabbajack')
        round_id = self.core.open_round()
        identity = gift['award_id']
        # Exercise overlapping identities explicitly, before any bid references
        # the fixture's lot. This connection only accesses test_run_UUID data.
        if round_id != identity:
            connection = get_connection()
            try:
                cursor = connection.cursor()
                cursor.execute('UPDATE auction_round SET isCurrent=0 WHERE roundId=?', round_id)
                cursor.execute('SET IDENTITY_INSERT auction_round ON')
                cursor.execute('''INSERT INTO auction_round(roundId,eventId,generation,itemId,itemSnapshot,settingsSnapshot,
                    introStartedAt,bidStartedAt,bidDeadline,hardDeadline)
                    SELECT ?,eventId,generation,itemId,itemSnapshot,settingsSnapshot,introStartedAt,
                        bidStartedAt,bidDeadline,hardDeadline FROM auction_round WHERE roundId=?''', identity, round_id)
                cursor.execute('SET IDENTITY_INSERT auction_round OFF')
                cursor.execute('DELETE FROM auction_round WHERE roundId=?', round_id)
                connection.commit()
            finally:
                connection.close()
        self.core.bid(self.alice, 5, identity)
        self.core.close_bidding()
        backend.tick()
        self.assertEqual(backend.owned_image(self.alice, identity)['slug'], 'thundergrumble')
        self.assertEqual(backend.owned_award(self.host, identity)['item']['slug'], 'wabbajack')
        self.core.assert_error('not_owned', backend.owned_image, self.host, identity)
        self.core.assert_error('not_owned', backend.owned_award, self.alice, identity)
        for invalid in (0, -1, True, 2147483648):
            self.core.assert_error('invalid_input', backend.owned_award, self.host, invalid)

    def test_http_gift_ownership_all_formats_and_retry_survive_real_restart(self):
        password = secrets.token_urlsafe(24)
        for actor in (self.host, self.alice):
            self.core.sql('UPDATE customer SET password=? WHERE customerId=?',
                          hash_password(password), int(actor['id'].split(':')[1]))
        server = AuctionServer()
        self.addCleanup(server.close)
        server.start()
        host, other = HttpSession(server.url), HttpSession(server.url)
        host.login(self.host['name'], password)
        other.login(self.alice['name'], password)
        payload = self.core.payload('grant_item', slug='thundergrumble')
        self.assertEqual(host.json('/auction/live/action', payload, csrf=False)[0], 403)
        self.assertEqual(other.json('/auction/live/action', payload)[0], 403)
        status, response = host.json('/auction/live/action', payload)
        self.assertEqual(status, 200)
        award = response['award']
        base = f'/auction/live/awards/{award["award_id"]}'
        for suffix in ('/image', '/deed', '/deed.webp', '/deed-full.webp', '/deed.png'):
            status, content = host.request(base + suffix)
            self.assertEqual(status, 200, suffix)
            if suffix == '/deed':
                self.assertIn(b'Host gift; no ears charged', content)
                self.assertNotIn(b'<dd>None</dd>', content)
            self.assertEqual(other.request(base + suffix)[0], 404, suffix)
        self.assertEqual(host.json('/auction/live/winnings')[1]['winnings'][0]['deed_url'], base + '/deed')
        self.assertIn((base + '/deed.webp').encode(), host.request('/listorder')[1])
        server.stop(crash=True)
        server.start()
        self.assertEqual(host.json('/auction/live/action', payload)[1]['award'], award)
        self.assertEqual(len(host.json('/auction/live/awards')[1]['winnings']), 1)
        self.assertEqual(host.request(base + '/deed')[0], 200)
        self.assertEqual(host.request('/auction/live/awards/2147483648/deed')[0], 422)
        # Ownership reads do not require joining a later event, even when the
        # account no longer has administrator privileges. Auction state still does.
        connection = get_connection()
        try:
            connection.execute('UPDATE customer SET isAdmin=0 WHERE customerId=?', int(self.host['id'].split(':')[1]))
            connection.execute('UPDATE auction_event SET isOpen=0 WHERE eventId=?', self.core.event)
            connection.execute('UPDATE auction_event SET isOpen=1 WHERE eventId=?', self.core.original)
            connection.commit()
            self.assertEqual(host.json('/auction/live/state')[0], 403)
            self.assertEqual(host.request(base + '/deed')[0], 200)
            self.assertEqual(len(host.json('/auction/live/awards')[1]['winnings']), 1)
            self.assertEqual(self.core.sql('SELECT COUNT(*) FROM auction_participant WHERE eventId=? AND customerId=?',
                                          self.core.original, int(self.host['id'].split(':')[1])), [(0,)])
        finally:
            connection.execute('UPDATE customer SET isAdmin=1 WHERE customerId=?', int(self.host['id'].split(':')[1]))
            connection.execute('UPDATE auction_event SET isOpen=0 WHERE eventId=?', self.core.original)
            connection.execute('UPDATE auction_event SET isOpen=1 WHERE eventId=?', self.core.event)
            connection.commit()
            connection.close()
        self.assertEqual(host.request('/logout', {}, form=True)[0], 200)
        self.assertEqual(host.request(base + '/deed')[0], 401)
        host.login(self.alice['name'], password)
        self.assertEqual(host.request(base + '/deed')[0], 404)
