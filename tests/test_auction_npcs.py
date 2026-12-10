"""NPC policy, money and recovery on the test runner's disposable SQL database."""
from concurrent.futures import ThreadPoolExecutor
import importlib
import os
import secrets
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from auction_process import AuctionServer, HttpSession
from auction_sql_fixture import SqlFixture
from gruk.auction import sql_backend as backend, sql_npcs
from gruk.security.passwords import hash_password


class SqlNpcTests(unittest.TestCase):
    def setUp(self):
        self.fixture = SqlFixture(os.environ['DB_NAME'])
        self.addCleanup(self.fixture.close)
        self.core = self.fixture.core
        self.sql, self.event = self.core.sql, self.core.event
        self.alice, self.bob, self.host = self.core.alice, self.core.bob, self.core.admin

    def settings(self, **changes):
        state = backend.get_room_state(self.host)
        return backend.perform_action(self.host, self.core.payload('settings',
            settings_revision=state['settings_revision'], settings=changes))

    def start(self, slug='thundergrumble', **changes):
        self.settings(**dict(dict(difficulty='hard', crowd_scaling=False, npc_round_funding=False), **changes))
        return self.core.open_round(slug)

    def due(self):
        self.sql('''UPDATE auction_npc_round SET nextAt=DATEADD(millisecond,-50,SYSUTCDATETIME()),
            lastBidAt=NULL WHERE eventId=?''', self.event)
        self.core.presence(self.alice)

    def npc_offer(self):
        self.due()
        with patch('gruk.auction.npc_policy.accepts_offer', return_value=True), \
                patch('gruk.auction.npc_policy.raise_amount', side_effect=lambda amount, *_: amount):
            backend.tick()
        return backend.get_room_state(self.host)

    def test_funding_and_policy_are_saved_once_without_customer_or_allowance_changes(self):
        self.sql('UPDATE auction_npc_participant SET balance=0 WHERE eventId=?', self.event)
        people = self.sql('SELECT customerId,balance,startingEars FROM auction_participant WHERE eventId=?', self.event)
        round_id = self.start(npc_round_funding=True)
        caps = dict(self.sql('SELECT npcId,ceiling FROM auction_npc_cap WHERE roundId=?', round_id))
        balances = self.sql('SELECT npcId,balance,startingEars FROM auction_npc_participant WHERE eventId=?', self.event)
        self.assertEqual(len(caps), 7)
        self.assertTrue(all(120 <= value <= 170 and value % 5 == 0 for value in caps.values()))
        self.assertEqual(balances, [(id_, max(cap, 150 if id_ == 6 else 0), 100) for id_, cap in sorted(caps.items())])
        self.assertEqual(self.sql('SELECT customerId,balance,startingEars FROM auction_participant WHERE eventId=?', self.event), people)
        self.assertEqual(self.sql("SELECT source,status,roundId FROM auction_adjustment_batch WHERE eventId=?", self.event), [('npc_funding','applied',round_id)])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_adjustment_row WHERE eventId=?', self.event), [(7,)])
        before = self.core.snapshot()
        importlib.reload(sql_npcs)
        with ThreadPoolExecutor(max_workers=4) as workers:
            list(workers.map(lambda _: backend.tick(), range(4)))
        self.assertEqual(self.core.snapshot(), before)
        self.settings(difficulty='easy', npc_round_funding=False)
        self.assertEqual(dict(self.sql('SELECT npcId,ceiling FROM auction_npc_cap WHERE roundId=?', round_id)), caps)
        self.assertEqual(self.sql('SELECT npcId,balance,startingEars FROM auction_npc_participant WHERE eventId=?', self.event), balances)

    def test_failed_round_funding_rolls_back_round_caps_and_all_credits(self):
        self.settings(difficulty='hard', npc_round_funding=True)
        self.sql('UPDATE auction_npc_participant SET balance=0 WHERE eventId=?', self.event)
        self.core.presence(self.alice)
        backend.tick()
        self.core.expire_phase()
        before = self.core.snapshot()
        with self.fixture.fail_statement('INSERT INTO auction_adjustment_row'), self.assertRaises(RuntimeError):
            backend.tick()
        self.assertEqual(self.core.snapshot(), before)
        backend.tick()
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_round WHERE eventId=?', self.event), [(1,)])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_adjustment_batch WHERE eventId=?', self.event), [(1,)])

    def test_concurrent_ticks_accept_one_offer_without_extending_deadline_or_exposing_caps(self):
        round_id = self.start()
        self.due()
        deadline = self.sql('SELECT bidDeadline,hardDeadline FROM auction_round WHERE roundId=?', round_id)
        with patch('gruk.auction.npc_policy.accepts_offer', return_value=True), ThreadPoolExecutor(max_workers=6) as workers:
            list(workers.map(lambda _: backend.tick(), range(6)))
        state = backend.get_room_state(self.alice)
        self.assertEqual(len(state['bids']), 1)
        self.assertTrue(state['round']['leader']['id'].startswith('npc:'))
        self.assertEqual(state['round']['amount'], 5)
        self.assertEqual(self.sql('SELECT bidDeadline,hardDeadline FROM auction_round WHERE roundId=?', round_id), deadline)
        self.assertNotIn('npc_budget', state['round'])
        self.assertTrue(all('balance' not in p and 'eligible' not in p for p in state['roster']))
        self.assertEqual(len([p for p in state['roster'] if p['kind']=='npc']), 7)
        self.core.assert_error('too_low', self.core.bid, self.alice, 5, round_id)
        self.core.bid(self.alice, 10, round_id)
        self.assertEqual(backend.get_room_state(self.alice)['round']['leader']['id'], self.alice['id'])
        self.core.assert_error('unauthenticated', backend.get_room_state, dict(id='npc:1', is_admin=True))

    def test_passes_are_consumed_and_stale_opportunities_never_burst_after_restart(self):
        self.start()
        self.due()
        with patch('gruk.auction.npc_policy.accepts_offer', return_value=False) as chance:
            backend.tick()
            backend.tick()
            self.assertEqual(chance.call_count, 1)
        self.assertEqual(self.sql('SELECT attempts FROM auction_npc_round WHERE eventId=?', self.event), [(1,)])
        self.sql('UPDATE auction_npc_round SET nextAt=DATEADD(second,-30,SYSUTCDATETIME()) WHERE eventId=?', self.event)
        importlib.reload(sql_npcs)
        with patch('gruk.auction.npc_policy.accepts_offer', side_effect=AssertionError('Expired chance rerolled')):
            backend.tick()
            backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['bids'], [])
        self.assertEqual(self.sql('SELECT attempts,budget FROM auction_npc_round WHERE eventId=?', self.event)[0], (11,11))

    def test_npc_sale_rollback_retry_and_ownership_never_touch_customer_money(self):
        round_id = self.start()
        state = self.npc_offer()
        npc = int(state['round']['leader']['id'].split(':')[1])
        people = self.sql('SELECT customerId,balance FROM auction_participant WHERE eventId=?', self.event)
        self.core.close_bidding()
        before = self.core.snapshot()
        with self.fixture.fail_statement('INSERT INTO auction_award'), self.assertRaises(RuntimeError):
            backend.tick()
        self.assertEqual(self.core.snapshot(), before)
        with ThreadPoolExecutor(max_workers=4) as workers:
            results = list(workers.map(lambda _: backend.settle_round(round_id, 'settle-npc-retry'), range(4)))
        self.assertTrue(all(row == results[0] for row in results))
        self.assertEqual(self.sql('SELECT balance FROM auction_npc_participant WHERE eventId=? AND npcId=?', self.event, npc), [(95,)])
        self.assertEqual(self.sql('SELECT customerId,balance FROM auction_participant WHERE eventId=?', self.event), people)
        self.assertEqual(self.sql('SELECT customerId,npcId,deedId FROM auction_award WHERE eventId=?', self.event), [(None,npc,None)])
        self.assertEqual(backend.get_winnings(self.alice), [])
        self.core.assert_error('not_owned', backend.owned_award, self.host, results[0]['award_id'])
        self.assertNotIn('deed_id', results[0])

    def test_finite_funds_quiet_period_and_empty_room_suppress_npc_bids(self):
        round_id = self.start()
        self.sql('UPDATE auction_npc_participant SET balance=0 WHERE eventId=?', self.event)
        self.npc_offer()
        self.assertEqual(backend.get_room_state(self.alice)['bids'], [])
        self.sql('UPDATE auction_npc_participant SET balance=100 WHERE eventId=?', self.event)
        self.due()
        self.sql('DELETE FROM auction_presence WHERE eventId=?', self.event)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['bids'], [])
        self.core.presence(self.alice)
        self.sql('''UPDATE auction_round SET bidDeadline=DATEADD(second,4,SYSUTCDATETIME()) WHERE roundId=?;
            UPDATE auction_room SET deadline=DATEADD(second,4,SYSUTCDATETIME()) WHERE eventId=?''', round_id, self.event)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['bids'], [])

    def queue_karr(self):
        round_id = self.start()
        self.sql('UPDATE auction_npc_participant SET balance=150 WHERE eventId=? AND npcId=6', self.event)
        self.core.bid(self.alice, 5, round_id)
        with patch('gruk.auction.sql_npcs.random', return_value=0) as chance:
            payload = self.core.payload('bid', round_id=round_id, amount=25)
            reply = backend.place_bid(self.bob, payload)
            self.assertEqual(backend.place_bid(self.bob, payload)['bid_id'], reply['bid_id'])
            self.assertEqual(chance.call_count, 1)
        return round_id

    def test_karr_receipt_one_counter_cooldown_and_no_deadline_extension(self):
        round_id = self.queue_karr()
        pending = self.sql('SELECT triggerBidId,pendingAmount FROM auction_npc_round WHERE roundId=?', round_id)[0]
        self.assertEqual(pending[1], 45)
        self.assertEqual(self.sql('''SELECT DATEDIFF(millisecond,b.acceptedAt,p.pendingDue)
            FROM auction_npc_round p JOIN auction_bid b ON b.bidId=p.triggerBidId WHERE p.roundId=?''', round_id), [(4500,)])
        self.sql('UPDATE auction_npc_round SET lastBidAt=DATEADD(second,-5,SYSUTCDATETIME()), pendingDue=DATEADD(millisecond,-50,SYSUTCDATETIME()) WHERE roundId=?', round_id)
        deadline = self.sql('SELECT bidDeadline FROM auction_round WHERE roundId=?', round_id)
        with ThreadPoolExecutor(max_workers=6) as workers:
            list(workers.map(lambda _: backend.tick(), range(6)))
        state = backend.get_room_state(self.host)
        self.assertEqual((state['round']['leader']['id'],state['round']['amount']), ('npc:6',45))
        self.assertEqual(state['round']['karr_counters'], 1)
        self.assertEqual(self.sql('SELECT bidDeadline FROM auction_round WHERE roundId=?', round_id), deadline)
        self.assertEqual(self.sql('SELECT attempts,triggerBidId FROM auction_npc_round WHERE roundId=?', round_id), [(0,None)])
        with patch('gruk.auction.sql_npcs.random', side_effect=AssertionError('Cooldown rerolled')):
            self.core.bid(self.alice, 70, round_id)
        self.assertEqual(self.sql('SELECT pendingDue FROM auction_npc_round WHERE roundId=?', round_id), [(None,)])

    def test_new_bid_cancels_karr_and_expired_counter_is_skipped(self):
        round_id = self.queue_karr()
        self.core.bid(self.alice, 30, round_id)
        self.assertEqual(self.sql('SELECT pendingDue FROM auction_npc_round WHERE roundId=?', round_id), [(None,)])
        with patch('gruk.auction.sql_npcs.random', return_value=0):
            self.core.bid(self.bob, 50, round_id)
        self.assertIsNotNone(self.sql('SELECT pendingDue FROM auction_npc_round WHERE roundId=?', round_id)[0][0])
        self.sql('UPDATE auction_npc_round SET lastBidAt=DATEADD(second,-7,SYSUTCDATETIME()), pendingDue=DATEADD(second,-2,SYSUTCDATETIME()) WHERE roundId=?', round_id)
        backend.tick()
        self.assertEqual(self.sql('SELECT pendingDue,karrCounters FROM auction_npc_round WHERE roundId=?', round_id), [(None,0)])
        self.assertEqual(backend.get_room_state(self.host)['round']['leader']['id'], self.bob['id'])

    def test_failed_karr_counter_rolls_back_bid_budget_and_cooldown_together(self):
        round_id = self.queue_karr()
        self.sql('UPDATE auction_npc_round SET lastBidAt=DATEADD(second,-5,SYSUTCDATETIME()), pendingDue=DATEADD(millisecond,-50,SYSUTCDATETIME()) WHERE roundId=?', round_id)
        before = self.core.snapshot()
        with self.fixture.fail_statement('UPDATE auction_npc_participant SET karrReadyAt=', after=True), self.assertRaises(RuntimeError):
            backend.tick()
        self.assertEqual(self.core.snapshot(), before)
        backend.tick()
        self.assertEqual(self.sql('SELECT karrCounters FROM auction_npc_round WHERE roundId=?', round_id), [(1,)])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_bid WHERE roundId=? AND npcId=6', round_id), [(1,)])

    def test_real_process_restart_skips_missed_npc_work_and_preserves_policy(self):
        self.start(npc_round_funding=True)
        password = secrets.token_urlsafe(24)
        self.sql('UPDATE customer SET password=? WHERE customerId=?', hash_password(password), int(self.alice['id'].split(':')[1]))
        self.sql('UPDATE auction_npc_round SET nextAt=DATEADD(second,-30,SYSUTCDATETIME()) WHERE eventId=?', self.event)
        caps = self.sql('SELECT * FROM auction_npc_cap WHERE eventId=?', self.event)
        server = AuctionServer()
        self.addCleanup(server.close)
        server.start()
        browser = HttpSession(server.url)
        browser.login(self.alice['name'], password)
        until = time.monotonic() + 5
        while time.monotonic() < until:
            attempts, budget = self.sql('SELECT attempts,budget FROM auction_npc_round WHERE eventId=?', self.event)[0]
            if attempts == budget:
                break
            time.sleep(.1)
        else:
            self.fail('Scheduler did not skip the expired opportunities')
        server.stop(crash=True)
        server.start()
        self.assertEqual(browser.json('/auction/live/state')[0], 200)
        self.assertEqual(browser.json('/auction/live/state')[1]['bids'], [])
        self.assertEqual(self.sql('SELECT * FROM auction_npc_cap WHERE eventId=?', self.event), caps)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM auction_adjustment_batch WHERE eventId=? AND source='npc_funding'", self.event), [(1,)])

    def test_pending_karr_survives_real_process_restart_without_a_second_chance(self):
        round_id = self.queue_karr()
        # Leave time to start/kill/restart the real server before the saved due time.
        self.sql('UPDATE auction_npc_round SET pendingDue=DATEADD(second,6,SYSUTCDATETIME()) WHERE roundId=?', round_id)
        server = AuctionServer()
        self.addCleanup(server.close)
        server.start()
        pending = self.sql('SELECT triggerBidId,pendingDue,pendingAmount FROM auction_npc_round WHERE roundId=?', round_id)
        server.stop(crash=True)
        server.start()
        self.assertEqual(self.sql('SELECT triggerBidId,pendingDue,pendingAmount FROM auction_npc_round WHERE roundId=?', round_id), pending)
        until = time.monotonic() + 8
        while time.monotonic() < until:
            if self.sql('SELECT karrCounters FROM auction_npc_round WHERE roundId=?', round_id) == [(1,)]:
                break
            time.sleep(.1)
        else:
            self.fail('The saved Karr counter did not resume')
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_bid WHERE roundId=? AND npcId=6', round_id), [(1,)])

    def add_customers(self, count):
        for _ in range(count):
            name = 'crowd' + uuid4().hex[:12]
            customer = self.sql('INSERT INTO customer(userid,isAdmin,isActive) OUTPUT INSERTED.customerId VALUES (?,0,1)', name)[0][0]
            self.sql("INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance) VALUES (?,?,'hundreds',100,100)", self.event, customer)
            actor = dict(id=f'customer:{customer}', name=name, is_admin=False)
            self.core.actors.append(actor)
            self.core.presence(actor)

    def test_crowd_snapshot_caps_and_live_rivalry_ratio_count_accounts_not_tabs(self):
        self.add_customers(5)
        self.core.presence(self.alice, tab='extra-test-tab')
        round_id = self.start(crowd_scaling=True, npc_round_funding=True)
        self.assertEqual(self.sql('SELECT policy,budget,ceiling,karrBudget FROM auction_npc_round WHERE roundId=?', round_id),
                         [('opening offers only',1,10,1)])
        self.assertTrue(all(cap <= 10 for (cap,) in self.sql('SELECT ceiling FROM auction_npc_cap WHERE roundId=?', round_id)))
        state = self.npc_offer()
        self.assertEqual(len(state['bids']), 1)
        self.due()
        backend.tick()
        self.assertEqual(len(backend.get_room_state(self.alice)['bids']), 1)
        self.assertEqual(self.sql('SELECT balance FROM auction_npc_participant WHERE eventId=? AND npcId=6', self.event), [(150,)])

    def test_restriction_blocks_future_npc_offers_but_preserves_accepted_winner(self):
        round_id = self.start()
        state = self.npc_offer()
        npc = state['round']['leader']['id']
        backend.perform_action(self.host, self.core.payload('restrict', actor_id=npc, restricted=True))
        self.core.assert_error('forbidden', backend.perform_action, self.alice,
                              self.core.payload('restrict', actor_id='npc:1', restricted=True))
        self.core.close_bidding()
        backend.tick()
        self.assertEqual(backend.get_room_state(self.host)['result']['winner_id'], npc)
        self.assertEqual(self.sql('SELECT charge FROM auction_round WHERE roundId=?', round_id), [(5,)])

    def test_live_attendance_stops_npc_rivalry_without_changing_snapshot(self):
        round_id = self.start()
        state = self.npc_offer()
        self.add_customers(5)
        self.npc_offer()
        self.assertEqual(backend.get_room_state(self.host)['bids'], state['bids'])
        self.assertEqual(self.sql('SELECT budget,policy FROM auction_npc_round WHERE roundId=?', round_id), [(11,'full difficulty')])

    def test_grail_crowd_keeps_four_opportunities_and_high_caps(self):
        self.add_customers(5)
        round_id = self.start('holy-grail', crowd_scaling=True, npc_round_funding=True)
        self.assertEqual(self.sql('SELECT policy,budget,ceiling,quietMs FROM auction_npc_round WHERE roundId=?', round_id),
                         [('limited Grail counters',4,250,2000)])
        self.assertTrue(all(180 <= cap <= 250 for (cap,) in self.sql('SELECT ceiling FROM auction_npc_cap WHERE roundId=?', round_id)))

    def test_host_alone_enables_npcs_and_departure_stops_them(self):
        presence = self.core.presence
        with patch.object(self.core, 'presence', side_effect=lambda *_: presence(self.host)):
            round_id = self.start()
            self.assertGreater(self.sql('SELECT budget FROM auction_npc_round WHERE roundId=?', round_id)[0][0], 0)
            state = self.npc_offer()
        self.assertEqual(len(state['bids']), 1)
        self.sql('DELETE FROM auction_presence WHERE eventId=?', self.event)
        self.sql('UPDATE auction_npc_round SET nextAt=DATEADD(second,-1,SYSUTCDATETIME()),lastBidAt=NULL WHERE roundId=?', round_id)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.host)['bids'], state['bids'])

    def test_unfunded_customers_without_host_cannot_enable_npcs(self):
        self.fixture.set_balance(self.alice['id'], 0)
        self.fixture.set_balance(self.bob['id'], 0)
        round_id = self.start(npc_round_funding=True)
        self.assertEqual(self.sql('SELECT budget,karrBudget FROM auction_npc_round WHERE roundId=?', round_id), [(0, 0)])
        self.assertEqual(self.npc_offer()['bids'], [])

    def test_grail_can_bid_four_seconds_before_close_but_not_inside_two(self):
        round_id = self.start('holy-grail', npc_round_funding=True)
        self.sql('UPDATE auction_round SET bidDeadline=DATEADD(second,4,SYSUTCDATETIME()) WHERE roundId=?', round_id)
        first = self.npc_offer()
        self.assertEqual(len(first['bids']), 1)
        self.sql('UPDATE auction_round SET bidDeadline=DATEADD(second,1,SYSUTCDATETIME()) WHERE roundId=?', round_id)
        self.assertEqual(self.npc_offer()['bids'], first['bids'])

    def test_off_mode_and_higher_balances_are_preserved_without_funding(self):
        self.sql('UPDATE auction_npc_participant SET balance=999 WHERE eventId=?', self.event)
        self.start(difficulty='off', npc_round_funding=True)
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_npc_round WHERE eventId=?', self.event), [(0,)])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_adjustment_batch WHERE eventId=?', self.event), [(0,)])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_npc_participant WHERE eventId=? AND balance=999', self.event), [(7,)])
