"""Future real-SQL acceptance; skips explicitly until Keenan implements the backend.

Run with scripts/test.py, AUCTION_SQL_ACCEPTANCE=1, and AUCTION_SQL_FIXTURE set
to an importable test-only module exposing create_fixture(database_name). No
fixture or implementation is included here, and skipped tests prove no SQL claims.

The factory owns and cleans its event/accounts using real committed SQL. Its
returned fixture supplies:
  actors: dict with admin/alice/bob trusted actor dictionaries (each starts at 100).
  open_round(slug='normal'): create an enabled ordinary/vanished lot, present
      Alice/Bob, disable NPC offers, and open a full bidding window; return state.
  expire_bidding(): move the stored close deadline before DB UTC, without settling.
  drain_result(): expire celebration/results via SQL timing fixtures and tick until
      the safe boundary; never invent a result or apply a batch itself.
  snapshot(): fresh SQL reads returning balances {actor_id: ears}, bids (saved
      rows), results (saved result dictionaries), adjustments (applied batch audit
      rows), generation, and active_round_count. Include persisted receipt/room
      state too, so snapshot equality detects hidden GET writes.
  set_balance(actor_id, ears): committed test-only SQL setup.
  fail_after_balance_write(): context manager injecting one connection/commit
      failure after a balance UPDATE, before the operation transaction commits.
  restart_backend(): close backend connections/caches and reload backend code;
      retain only committed SQL, with no simulator or copied Python room state.
  close(): remove its fixture rows, restoring any seed event selection.

Adapt fixture setup to the final DDL, not these behavioral assertions. Fixture
setup may use privileged SQL on the disposable DB; backend operations must also
be tested separately with restricted runtime credentials before production.
"""
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
import os
import re
import unittest
from uuid import uuid4

from gruk.auction import sql_backend
from gruk.auction.contracts import AuctionError, MAX_BALANCE


@unittest.skipUnless(os.getenv('AUCTION_SQL_ACCEPTANCE') == '1',
                     'Real SQL auction acceptance requires explicit AUCTION_SQL_ACCEPTANCE=1')
class SqlAuctionAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database = os.getenv('DB_NAME', '')
        if not re.fullmatch(r'test_run_[0-9a-f]{32}', cls.database):
            raise RuntimeError('Use python scripts/test.py; SQL acceptance requires its disposable database')
        # Detect the deliberate current scaffold without calling any SQL operation.
        # Remove this check when get_room_state has an implemented query body.
        if '_pending' in sql_backend.get_room_state.__code__.co_names:
            raise unittest.SkipTest('SQL auction is unimplemented; no SQL acceptance claim')
        fixture_module = os.getenv('AUCTION_SQL_FIXTURE', '')
        if not fixture_module:
            raise RuntimeError('Implemented SQL acceptance requires AUCTION_SQL_FIXTURE; see module docstring')
        cls.fixture_factory = staticmethod(import_module(fixture_module).create_fixture)
        from gruk.database.connection import get_connection
        connection = get_connection()
        try:
            actual = connection.cursor().execute('SELECT DB_NAME()').fetchone()[0]
            if actual != cls.database:
                raise RuntimeError('Connected database does not match the disposable test database')
        finally:
            connection.close()

    def setUp(self):
        self.fixture = self.fixture_factory(self.database)
        self.addCleanup(self.fixture.close)
        self.admin = self.fixture.actors['admin']
        self.alice = self.fixture.actors['alice']
        self.bob = self.fixture.actors['bob']

    def open_round(self, slug='normal'):
        self.state = self.fixture.open_round(slug=slug)
        self.assertFalse(self.state['simulation'], 'SQL tests must never use simulated state')
        self.assertEqual(self.fixture.snapshot()['active_round_count'], 1)

    def payload(self, action, **values):
        return dict(action=action, generation=self.state['generation'],
                    request_id=uuid4().hex, **values)

    def bid_payload(self, amount):
        return self.payload('bid', round_id=self.state['round']['id'], amount=amount)

    def assert_auction_error(self, code, function, *args):
        with self.assertRaises(AuctionError) as caught:
            function(*args)
        self.assertEqual(caught.exception.code, code)

    def settle(self):
        self.fixture.expire_bidding()
        sql_backend.tick()
        return sql_backend.get_room_state(self.alice)['result']

    def test_competing_connections_accept_one_equal_offer_and_retry_after_close(self):
        self.open_round()
        alice_data, bob_data = self.bid_payload(15), self.bid_payload(15)
        def attempt(pair):
            person, data = pair
            try:
                return person, data, sql_backend.place_bid(person, data)
            except AuctionError as error:
                return person, data, error.code
        with ThreadPoolExecutor(max_workers=2) as workers:
            replies = list(workers.map(attempt, ((self.alice, alice_data), (self.bob, bob_data))))
        accepted = [reply for reply in replies if isinstance(reply[2], dict)]
        self.assertEqual(len(accepted), 1)
        self.assertIn('too_low', [reply[2] for reply in replies if isinstance(reply[2], str)])
        person, data, receipt = accepted[0]
        self.assertEqual(receipt['status'], 'accepted')
        result = self.settle()
        self.assertEqual(result['offer'], 15)
        retried = sql_backend.place_bid(person, data)
        self.assertEqual(retried['bid_id'], receipt['bid_id'])
        self.assertEqual(len(self.fixture.snapshot()['bids']), 1)
        self.assert_auction_error('request_conflict', sql_backend.place_bid, person, dict(data, amount=20))

    def test_duplicate_settlement_across_connections_and_restart_charges_once(self):
        self.open_round()
        sql_backend.place_bid(self.alice, self.bid_payload(20))
        self.fixture.expire_bidding()
        round_id = self.state['round']['id']
        with ThreadPoolExecutor(max_workers=4) as workers:
            results = list(workers.map(lambda operation: sql_backend.settle_round(round_id, operation),
                                       ['settle-same-request'] * 4))
        self.assertTrue(all(result == results[0] for result in results))
        self.assertEqual(results[0]['charge'], 20)
        before = self.fixture.snapshot()
        self.assertEqual(before['balances'][self.alice['id']], 80)
        self.assertEqual(len(before['results']), 1)
        self.fixture.restart_backend()
        self.assertEqual(sql_backend.settle_round(round_id, 'settle-after-restart'), results[0])
        after = self.fixture.snapshot()
        for key in ('balances', 'results', 'bids', 'adjustments', 'generation', 'active_round_count'):
            self.assertEqual(after[key], before[key])

    def test_failure_after_balance_update_rolls_back_then_recovers_same_winner(self):
        self.open_round()
        sql_backend.place_bid(self.alice, self.bid_payload(25))
        self.fixture.expire_bidding()
        with self.fixture.fail_after_balance_write():
            with self.assertRaises(Exception):
                sql_backend.settle_round(self.state['round']['id'], 'failed-settlement')
        snapshot = self.fixture.snapshot()
        self.assertEqual(snapshot['balances'][self.alice['id']], 100)
        self.assertEqual(snapshot['results'], [])
        result = sql_backend.settle_round(self.state['round']['id'], 'failed-settlement')
        self.assertEqual(result['winner_id'], self.alice['id'])
        self.assertEqual(result['charge'], 25)
        self.assertEqual(self.fixture.snapshot()['balances'][self.alice['id']], 75)

    def test_deadline_funds_self_bid_and_stale_round_are_checked_in_sql(self):
        self.open_round()
        self.assert_auction_error('insufficient_funds', sql_backend.place_bid,
                                  self.alice, self.bid_payload(101))
        sql_backend.place_bid(self.alice, self.bid_payload(10))
        self.assert_auction_error('already_leading', sql_backend.place_bid,
                                  self.alice, self.bid_payload(15))
        self.assert_auction_error('stale_round', sql_backend.place_bid, self.bob,
                                  dict(self.bid_payload(20), round_id=-1))
        self.fixture.expire_bidding()
        self.assert_auction_error('round_closed', sql_backend.place_bid, self.bob, self.bid_payload(20))
        self.assertEqual(len(self.fixture.snapshot()['bids']), 1)

    def test_state_get_is_read_only_and_other_balance_and_ownership_are_private(self):
        self.open_round()
        sql_backend.place_bid(self.alice, self.bid_payload(10))
        self.settle()
        before = self.fixture.snapshot()
        for _ in range(3):
            state = sql_backend.get_room_state(self.bob)
            self.assertNotIn('admin', state)
            self.assertTrue(all('balance' not in row for row in state['roster']))
            self.assertEqual(sql_backend.get_winnings(self.bob), [])
        self.assertEqual(self.fixture.snapshot(), before)
        self.assert_auction_error('not_owned', sql_backend.owned_image, self.bob, self.state['round']['id'])
        self.assertIsInstance(sql_backend.owned_image(self.alice, self.state['round']['id'])['image'], str)

    def test_queued_batch_applies_after_charge_once_and_reset_preserves_receipts(self):
        self.open_round()
        data = self.bid_payload(20)
        receipt = sql_backend.place_bid(self.alice, data)
        grant = self.payload('adjust_balances', mode='grant', scope='customers',
                             amount=7, reason='SQL acceptance grant')
        self.assertEqual(sql_backend.adjust_auction_balances(self.admin, grant)['status'], 'queued')
        sql_backend.perform_action(self.admin, self.payload('pause'))
        sql_backend.perform_action(self.admin, self.payload('reset_room'))
        self.settle()
        self.fixture.drain_result()
        snapshot = self.fixture.snapshot()
        self.assertEqual(snapshot['balances'][self.alice['id']], 87)
        self.assertEqual(snapshot['balances'][self.bob['id']], 107)
        self.assertEqual(len(snapshot['adjustments']), 1)
        self.assertEqual(len(snapshot['results']), 1)
        self.assertEqual(snapshot['generation'], self.state['generation'] + 1)
        self.assertEqual(sql_backend.adjust_auction_balances(self.admin, grant)['status'], 'applied')
        self.assertEqual(sql_backend.place_bid(self.alice, data)['bid_id'], receipt['bid_id'])
        self.assertEqual(self.fixture.snapshot(), snapshot)

    def test_overflowing_batch_updates_no_recipient_and_retains_winnings(self):
        self.open_round()
        sql_backend.place_bid(self.alice, self.bid_payload(20))
        sql_backend.perform_action(self.admin, self.payload('pause'))
        self.settle()
        self.fixture.drain_result()
        self.fixture.set_balance(self.bob['id'], MAX_BALANCE)
        before = self.fixture.snapshot()
        grant = self.payload('adjust_balances', mode='grant', scope='customers',
                             amount=1, reason='Atomic overflow check')
        result = sql_backend.adjust_auction_balances(self.admin, grant)
        self.assertEqual(result['status'], 'failed')
        after = self.fixture.snapshot()
        self.assertEqual(after['balances'], before['balances'])
        self.assertEqual(after['adjustments'], before['adjustments'])
        self.assertEqual(after['results'], before['results'])

    def test_unsold_has_no_winner_charge_or_download(self):
        self.open_round()
        result = self.settle()
        self.assertEqual(result['outcome'], 'unsold')
        self.assertIsNone(result['winner_id'])
        self.assertEqual(result['charge'], 0)
        self.assertEqual(self.fixture.snapshot()['balances'][self.alice['id']], 100)
        self.assertEqual(sql_backend.get_winnings(self.alice), [])
        self.assert_auction_error('not_owned', sql_backend.owned_image, self.alice, self.state['round']['id'])

    def test_vanished_records_offer_without_charge_or_owned_image(self):
        self.open_round('vanished')
        sql_backend.place_bid(self.alice, self.bid_payload(25))
        result = self.settle()
        self.assertEqual(result['outcome'], 'vanished')
        self.assertEqual(result['winner_id'], self.alice['id'])
        self.assertEqual(result['offer'], 25)
        self.assertEqual(result['charge'], 0)
        self.assertEqual(self.fixture.snapshot()['balances'][self.alice['id']], 100)
        self.assertEqual(sql_backend.get_winnings(self.alice)[0]['outcome'], 'vanished')
        self.assert_auction_error('not_owned', sql_backend.owned_image, self.alice, self.state['round']['id'])


if __name__ == '__main__':
    unittest.main()
