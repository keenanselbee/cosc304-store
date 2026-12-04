"""basic auction transactions on the test runner's disposable sql database"""
from concurrent.futures import ThreadPoolExecutor
import importlib
import os
import re
import unittest
from unittest.mock import patch
from uuid import uuid4

from gruk.auction import sql_backend as backend
from gruk.auction.contracts import AuctionError
from gruk.database.connection import get_connection


class SqlAuctionTests(unittest.TestCase):
    def sql(self, query, *parameters):
        connection = get_connection()
        try:
            cursor = connection.cursor().execute(query, *parameters)
            rows = [tuple(row) for row in cursor.fetchall()] if cursor.description else []
            connection.commit()
            return rows
        finally:
            connection.close()

    def setUp(self):
        if not re.fullmatch(r'test_run_[0-9a-f]{32}', os.getenv('DB_NAME', '')):
            self.skipTest('use scripts/test.py with a disposable database')
        self.original = self.sql('SELECT eventId FROM auction_event WHERE isOpen=1')[0][0]
        self.sql('UPDATE auction_event SET isOpen=0 WHERE eventId=?', self.original)
        self.event = self.sql("INSERT INTO auction_event(eventName,isOpen) OUTPUT INSERTED.eventId VALUES ('sql test',1)")[0][0]
        self.sql('INSERT INTO auction_room(eventId) VALUES (?)', self.event)
        self.sql('''INSERT INTO auction_event_item(eventId,itemId,position,isEnabled)
            SELECT ?,itemId,position,isEnabled FROM auction_event_item WHERE eventId=?''', self.event, self.original)
        self.actors = []
        for index in range(3):
            name = 'sql' + uuid4().hex[:16]
            customer = self.sql('''INSERT INTO customer(userid,isAdmin,isActive)
                OUTPUT INSERTED.customerId VALUES (?,?,1)''', name, index == 2)[0][0]
            self.sql('''INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance)
                VALUES (?,?,'hundreds',100,100)''', self.event, customer)
            self.actors.append(dict(id=f'customer:{customer}', name=name, is_admin=index == 2))
        self.alice, self.bob, self.admin = self.actors
        self.addCleanup(self.cleanup)

    def cleanup(self):
        for table in ('auction_request_receipt', 'auction_bid', 'auction_round', 'auction_presence',
                      'auction_participant', 'auction_room', 'auction_event_item', 'auction_event'):
            self.sql(f'DELETE FROM {table} WHERE eventId=?', self.event)
        for actor in self.actors:
            self.sql('DELETE FROM customer WHERE customerId=?', int(actor['id'].split(':')[1]))
        self.sql('UPDATE auction_event SET isOpen=1 WHERE eventId=?', self.original)

    def payload(self, action, **values):
        state = backend.get_room_state(self.alice)
        return dict(action=action, generation=state['generation'], request_id=uuid4().hex, **values)

    def presence(self, actor, tab='test-tab-123', visible=True, session='a' * 64):
        return backend.update_presence(actor, dict(tab_id=tab, visible=visible,
            generation=backend.get_room_state(actor)['generation']), session)

    def expire_phase(self):
        self.sql('UPDATE auction_room SET deadline=DATEADD(second,-1,SYSUTCDATETIME()) WHERE eventId=?', self.event)

    def open_round(self, slug='thundergrumble'):
        position = self.sql('''SELECT q.position FROM auction_event_item q JOIN auction_item i ON i.itemId=q.itemId
            WHERE q.eventId=? AND i.slug=?''', self.event, slug)[0][0]
        self.sql('UPDATE auction_room SET lineupPosition=? WHERE eventId=?', position, self.event)
        self.presence(self.alice)
        self.presence(self.bob)
        backend.tick()
        self.expire_phase()
        backend.tick()
        self.expire_phase()
        backend.tick()
        state = backend.get_room_state(self.alice)
        self.assertEqual(state['phase'], 'bidding')
        self.assertFalse(state['simulation'])
        return state['round']['id']

    def close_bidding(self):
        self.sql('''UPDATE auction_round SET bidStartedAt=DATEADD(second,-30,SYSUTCDATETIME()),
            bidDeadline=DATEADD(second,-1,SYSUTCDATETIME()) WHERE eventId=? AND isCurrent=1''', self.event)
        self.expire_phase()

    def bid(self, actor, amount, round_id):
        return backend.place_bid(actor, self.payload('bid', round_id=round_id, amount=amount))

    def assert_error(self, code, function, *args):
        with self.assertRaises(AuctionError) as caught:
            function(*args)
        self.assertEqual(caught.exception.code, code)

    def snapshot(self):
        return [self.sql(f'SELECT * FROM {table} WHERE eventId=?', self.event) for table in
                ('auction_room', 'auction_round', 'auction_bid', 'auction_participant', 'auction_request_receipt')]

    def test_competing_bids_one_winner_and_duplicate_requests(self):
        round_id = self.open_round()
        payload = self.payload('bid', round_id=round_id, amount=10)

        def offer(actor):
            try:
                return backend.place_bid(actor, payload)
            except AuctionError as error:
                return error.code

        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(offer, (self.alice, self.bob)))
        self.assertEqual(sum(isinstance(result, dict) for result in results), 1)
        self.assertIn('too_low', results)
        winner = self.actors[next(index for index, result in enumerate(results) if isinstance(result, dict))]
        accepted = next(result for result in results if isinstance(result, dict))
        before = self.snapshot()
        self.assertEqual(backend.place_bid(winner, payload)['bid_id'], accepted['bid_id'])
        self.assertEqual(self.snapshot(), before)
        self.assert_error('request_conflict', backend.place_bid, winner, dict(payload, amount=15))
        self.close_bidding()
        with ThreadPoolExecutor(max_workers=4) as workers:
            awards = list(workers.map(lambda _: backend.settle_round(round_id, uuid4().hex), range(4)))
        self.assertTrue(all(award == awards[0] for award in awards))
        self.assertEqual(backend.get_room_state(winner)['me']['balance'], 90)
        self.assertEqual(len(backend.get_winnings(winner)), 1)
        self.assertEqual(backend.place_bid(winner, payload)['bid_id'], accepted['bid_id'])

    def test_settlement_rollback_restart_and_private_saved_artwork(self):
        round_id = self.open_round()
        self.bid(self.alice, 15, round_id)
        self.close_bidding()
        before = self.snapshot()
        encode = backend.encode

        def fail_result(value):
            if isinstance(value, dict) and 'outcome' in value:
                raise RuntimeError('test failure after balance update')
            return encode(value)

        with patch.object(backend, 'encode', side_effect=fail_result):
            with self.assertRaises(RuntimeError):
                backend.settle_round(round_id, uuid4().hex)
        self.assertEqual(self.snapshot(), before)
        importlib.reload(backend)
        backend.tick()
        award = backend.get_winnings(self.alice)[0]
        self.assertEqual(award['charge'], 15)
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 85)
        self.assertEqual(backend.get_winnings(self.bob), [])
        self.assert_error('not_owned', backend.owned_image, self.bob, round_id)
        self.assertEqual(backend.owned_image(self.alice, round_id)['slug'], 'thundergrumble')
        before = self.snapshot()
        for _ in range(3):
            backend.get_room_state(self.alice)
            backend.get_winnings(self.alice)
            backend.owned_image(self.alice, round_id)
        self.assertEqual(self.snapshot(), before)

    def test_deadline_funds_identity_and_admin_validation(self):
        round_id = self.open_round()
        self.assert_error('insufficient_funds', self.bid, dict(self.alice, balance=999999), 105, round_id)
        self.assert_error('invalid_input', self.bid, self.alice, True, round_id)
        self.assert_error('forbidden', backend.perform_action, dict(self.alice, is_admin=True), self.payload('pause'))
        self.assert_error('stale_generation', backend.place_bid, self.alice,
                          dict(self.payload('bid', round_id=round_id, amount=5), generation=0))
        self.bid(self.alice, 5, round_id)
        self.assert_error('already_leading', self.bid, self.alice, 10, round_id)
        self.close_bidding()
        self.assert_error('round_closed', self.bid, self.bob, 10, round_id)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 95)

    def test_unsold_and_vanished_have_no_charge_or_owned_art(self):
        round_id = self.open_round('unobtainium')
        self.bid(self.alice, 10, round_id)
        self.close_bidding()
        result = backend.settle_round(round_id, uuid4().hex)
        self.assertEqual((result['outcome'], result['charge']), ('vanished', 0))
        self.assert_error('not_owned', backend.owned_image, self.alice, round_id)
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 100)
        for _ in range(2):
            self.expire_phase()
            backend.tick()
        next_round = self.open_round()
        self.close_bidding()
        result = backend.settle_round(next_round, uuid4().hex)
        self.assertEqual((result['outcome'], result['charge'], result['winner_id']), ('unsold', 0, None))

    def test_settings_pause_reset_and_presence_keep_money_and_winnings(self):
        round_id = self.open_round()
        backend.perform_action(self.admin, self.payload('pause'))
        self.assert_error('round_busy', backend.perform_action, self.admin, self.payload('reset_room'))
        state = backend.get_room_state(self.admin)
        backend.perform_action(self.admin, self.payload('settings', settings={'opening': 20}, settings_revision=state['settings_revision']))
        state = backend.get_room_state(self.alice)
        self.assertEqual((state['round']['opening'], state['settings']['opening']), (5, 20))
        self.bid(self.alice, 5, round_id)
        self.close_bidding()
        backend.tick()
        for _ in range(2):
            self.expire_phase()
            backend.tick()
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'waiting')
        payload = self.payload('reset_room')
        backend.perform_action(self.admin, payload)
        backend.perform_action(self.admin, payload)
        self.assertEqual(backend.get_room_state(self.alice)['generation'], 2)
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 95)
        self.assertEqual(len(backend.get_winnings(self.alice)), 1)
        self.presence(self.alice, session='b' * 64)
        self.presence(self.alice, visible=False, session='a' * 64)
        roster = backend.get_room_state(self.alice)['roster']
        self.assertTrue(next(person for person in roster if person['id'] == self.alice['id'])['present'])

    def test_multiple_schedulers_and_empty_room_recovery(self):
        self.presence(self.alice)
        with ThreadPoolExecutor(max_workers=4) as workers:
            list(workers.map(lambda _: backend.tick(), range(4)))
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'gathering')
        self.expire_phase()
        with ThreadPoolExecutor(max_workers=4) as workers:
            list(workers.map(lambda _: backend.tick(), range(4)))
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_round WHERE eventId=? AND isCurrent=1', self.event), [(1,)])
        self.expire_phase()
        backend.tick()
        self.sql('DELETE FROM auction_presence WHERE eventId=?', self.event)
        self.close_bidding()
        importlib.reload(backend)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'celebration')
        for _ in range(2):
            self.expire_phase()
            backend.tick()
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'waiting')

    def test_manual_start_and_bid_extension_respect_the_hard_deadline(self):
        state = backend.get_room_state(self.admin)
        backend.perform_action(self.admin, self.payload('settings', settings={'auto_start': False},
                                                        settings_revision=state['settings_revision']))
        self.presence(self.alice)
        self.presence(self.bob)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'waiting')
        backend.perform_action(self.admin, self.payload('resume'))
        for _ in range(2):
            self.expire_phase()
            backend.tick()
        round_id = backend.get_room_state(self.alice)['round']['id']
        self.sql('''UPDATE auction_round SET bidStartedAt=DATEADD(second,-15,SYSUTCDATETIME()),
            bidDeadline=DATEADD(second,2,SYSUTCDATETIME()),hardDeadline=DATEADD(second,3,SYSUTCDATETIME())
            WHERE roundId=?''', round_id)
        before = backend.get_room_state(self.alice)['round']
        payload = self.payload('bid', round_id=round_id, amount=5)
        after = backend.place_bid(self.alice, payload)['state']['round']
        self.assertGreater(after['bid_deadline'], before['bid_deadline'])
        self.assertEqual(after['bid_deadline'], before['hard_deadline'])
        self.assertEqual(after['bid_started_at'], before['bid_started_at'])
        self.assertEqual(backend.place_bid(self.alice, payload)['state']['round']['bid_deadline'], after['bid_deadline'])
