"""Deterministic simulation contracts; no database or scheduler thread required."""
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
import os
import unittest
from unittest.mock import patch

from flask import Flask

from gruk.auction.contracts import AuctionError, MAX_BALANCE
from gruk.auction.rehearsal import RehearsalRoom
from gruk.auction import sql_backend
from gruk.auction.runtime import configure_auction


ITEMS = [dict(id=1, slug='test-sword', name='Test sword', image='sword.png', height=100),
         dict(id=2, slug='unobtainium', name='Unobtainium', image='ore.png', height=100)]


def actor(number=1, balance=100, admin=False):
    return dict(id=f'customer:{number}', name=f'Guest {number}', balance=balance,
                starting_ears=balance, is_admin=admin)


class RehearsalTests(unittest.TestCase):
    def setUp(self):
        self.now = 1000000
        self.room = RehearsalRoom(ITEMS, clock=lambda: self.now)
        self.alice, self.bob, self.admin = actor(), actor(2), actor(99, admin=True)
        self.counter = 0
        self.admin_action('settings', settings_revision=1, settings={'difficulty': 'off'})

    def action(self, person, action, **values):
        self.counter += 1
        data = dict(action=action, generation=self.room.generation,
                    request_id=f'request-{self.counter:06d}', **values)
        return self.room.perform_action(person, data)

    def admin_action(self, action, **values):
        return self.action(self.admin, action, **values)

    def presence(self, person, visible=True, tab='test-tab-0001', session='session-one'):
        return self.room.update_presence(person, dict(tab_id=tab, visible=visible,
                                                    generation=self.room.generation), session)

    def advance(self):
        self.now = self.room.deadline
        for person in (self.alice, self.bob):
            self.presence(person)
        self.room.tick()

    def open_round(self):
        self.presence(self.alice)
        self.presence(self.bob)
        self.advance()
        self.advance()
        self.assertEqual(self.room.phase, 'bidding')

    def bid(self, person, amount):
        return self.action(person, 'bid', round_id=self.room.round['id'], amount=amount)

    def error(self, code, function, *args, **kwargs):
        with self.assertRaises(AuctionError) as caught:
            function(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)
        return caught.exception

    def finish_round(self):
        self.advance()
        self.advance()
        self.advance()

    def test_shared_bids_keep_submitted_amount_and_never_extend_deadline(self):
        self.open_round()
        deadline = self.room.deadline
        self.bid(self.alice, 15)
        self.bid(self.bob, 35)
        state = self.room.get_room_state(self.alice)
        self.assertEqual(state['round']['leader']['id'], self.bob['id'])
        self.assertEqual(state['round']['amount'], 35)
        self.assertEqual(state['deadline'], deadline)
        self.assertEqual(state['me']['balance'], 100)
        self.error('too_low', self.bid, self.alice, 39)

    def test_bid_guards_stale_identity_self_bid_funds_and_exact_deadline(self):
        self.open_round()
        self.error('stale_generation', self.room.perform_action, self.alice,
                   dict(action='bid', request_id='stale-gen-001', generation=0,
                        round_id=self.room.round['id'], amount=5))
        self.error('stale_round', self.action, self.alice, 'bid', round_id=999, amount=5)
        self.error('insufficient_funds', self.bid, self.alice, 101)
        self.error('invalid_input', self.bid, self.alice, True)
        self.bid(self.alice, 5)
        self.error('already_leading', self.bid, self.alice, 10)
        self.now = self.room.deadline
        self.presence(self.bob)
        self.error('round_closed', self.bid, self.bob, 10)
        self.assertEqual(len(self.room.bids), 1)

    def test_restricting_leader_preserves_accepted_bid_and_blocks_future_offers(self):
        self.open_round()
        self.bid(self.alice, 20)
        self.admin_action('restrict', actor_id=self.alice['id'], restricted=True)
        self.error('not_present', self.bid, self.alice, 25)
        self.admin_action('pause')
        self.finish_round()
        self.assertEqual(self.room.results[-1]['winner_id'], self.alice['id'])
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 80)
        self.assertEqual(len(self.room.results), 1)

    def test_boolean_generation_and_revision_cannot_identify_room_or_settings(self):
        self.error('stale_generation', self.room.update_presence, self.alice,
                   dict(tab_id='test-tab-boolean', visible=True, generation=True), 'session')
        self.error('stale_generation', self.room.perform_action, self.admin,
                   dict(action='pause', request_id='boolean-gen-001', generation=True))
        self.error('stale_settings', self.admin_action, 'settings',
                   settings_revision=True, settings={'opening': 10})

    def test_exact_retry_is_actor_bound_and_survives_reset(self):
        self.open_round()
        data = dict(action='bid', request_id='repeat-bid-001', generation=1,
                    round_id=1, amount=5)
        first = self.room.perform_action(self.alice, data)
        again = self.room.perform_action(self.alice, data.copy())
        self.assertEqual(first['bid_id'], again['bid_id'])
        self.error('request_conflict', self.room.perform_action, self.alice, dict(data, amount=10))
        self.room.perform_action(self.bob, dict(data, amount=10))
        self.admin_action('pause')
        self.admin_action('reset_room')
        self.finish_round()
        self.assertEqual(self.room.generation, 2)
        retried = self.room.perform_action(self.alice, data)
        self.assertEqual(retried['bid_id'], first['bid_id'])
        self.assertEqual(len(self.room.bids), 2)
        self.assertEqual(self.room.people[self.bob['id']]['balance'], 90)

    def test_simultaneous_equal_offers_accept_only_one_and_retries_share_receipt(self):
        self.open_round()
        def offer(person):
            data = dict(action='bid', request_id='parallel-bid-001', generation=1,
                        round_id=1, amount=5)
            try:
                return self.room.perform_action(person, data)
            except AuctionError as error:
                return error.code
        with ThreadPoolExecutor(max_workers=2) as workers:
            replies = list(workers.map(offer, (self.alice, self.bob)))
        self.assertEqual(sum(isinstance(reply, dict) for reply in replies), 1)
        self.assertIn('too_low', replies)
        self.assertEqual(len(self.room.bids), 1)
        winner = self.alice if self.room.bids[0]['actor_id'] == self.alice['id'] else self.bob
        with ThreadPoolExecutor(max_workers=4) as workers:
            receipts = list(workers.map(offer, [winner] * 4))
        self.assertTrue(all(receipt['bid_id'] == 1 for receipt in receipts))
        self.assertEqual(len(self.room.bids), 1)

    def test_settlement_fault_holds_until_one_charge_and_one_result(self):
        self.open_round()
        self.bid(self.alice, 20)
        self.admin_action('fault', enabled=True)
        self.advance()
        self.assertEqual(self.room.phase, 'settlement_pending')
        for _ in range(3):
            self.room.tick()
        self.assertEqual(self.room.results, [])
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 100)
        self.admin_action('fault', enabled=False)
        self.room.tick()
        for _ in range(3):
            self.room.tick()
        self.assertEqual(self.room.phase, 'celebration')
        self.assertEqual(len(self.room.results), 1)
        self.assertEqual(self.room.results[0]['charge'], 20)
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 80)
        self.assertEqual(self.room.owned_image(self.alice, 1)['slug'], 'test-sword')
        self.error('not_owned', self.room.owned_image, self.bob, 1)

    def test_sale_finishes_before_each_items_full_effect_window(self):
        for slug, effect_seconds in [('test-sword', 3), ('unobtainium', 10),
                                     ('wabbajack', 18), ('seven-wish-orbs', 36)]:
            with self.subTest(item=slug):
                self.setUp()
                self.room.items = [dict(ITEMS[0], slug=slug)]
                self.open_round()
                self.bid(self.alice, 5)
                self.advance()
                result = self.room.results[0]
                self.assertEqual(result['post_sale_at'], result['settled_at'] + 3000)
                self.assertEqual(self.room.deadline,
                                 result['post_sale_at'] + effect_seconds * 1000)
                self.now = result['post_sale_at'] - 1
                self.room.tick()
                self.assertEqual(self.room.phase, 'celebration')
                self.now = result['post_sale_at']
                self.room.tick()
                self.assertEqual(self.room.phase, 'celebration')
                self.advance()
                self.assertEqual(self.room.phase, 'results')
                self.assertEqual(len(self.room.results), 1)

    def test_unsold_and_vanished_have_no_charge_or_download(self):
        for slug, bid, outcome in [('test-sword', False, 'unsold'),
                                   ('unobtainium', True, 'vanished')]:
            with self.subTest(outcome=outcome):
                self.setUp()
                self.admin_action('pause')
                self.admin_action('select_item', slug=slug)
                self.admin_action('resume')
                self.open_round()
                if bid:
                    self.bid(self.alice, 25)
                self.advance()
                result = self.room.results[0]
                self.assertEqual(result['outcome'], outcome)
                if not bid:
                    self.assertIsNone(result['post_sale_at'])
                    self.assertEqual(self.room.deadline, result['settled_at'])
                self.assertEqual(result['charge'], 0)
                self.assertEqual(self.room.people[self.alice['id']]['balance'], 100)
                self.assertEqual(len(self.room.get_winnings(self.alice)), int(bid))
                self.error('not_owned', self.room.owned_image, self.alice, 1)

    def test_pause_drains_round_then_queued_grant_and_reset_preserve_history(self):
        self.open_round()
        self.bid(self.alice, 20)
        self.admin_action('pause')
        grant = self.admin_action('adjust_balances', mode='grant', scope='customers',
                                  amount=7, reason='Class exercise')
        self.admin_action('reset_room')
        self.assertEqual(grant['status'], 'queued')
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 100)
        self.finish_round()
        self.assertEqual(self.room.phase, 'waiting')
        self.assertTrue(self.room.paused)
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 87)
        self.assertEqual(self.room.people[self.bob['id']]['balance'], 107)
        self.assertEqual(len(self.room.results), 1)
        self.assertEqual(self.room.position, 0)
        self.assertEqual([p['status'] for p in self.room.pending], ['applied', 'applied'])
        self.assertEqual(self.room.settings['difficulty'], 'off')

    def test_balance_reset_runs_after_charge_and_batch_overflow_changes_nobody(self):
        self.open_round()
        self.bid(self.alice, 20)
        self.admin_action('pause')
        self.admin_action('adjust_balances', mode='reset', scope='customers', reason='Reset allowances')
        self.finish_round()
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 100)
        self.assertEqual(self.room.results[0]['charge'], 20)
        self.room.people[self.bob['id']]['balance'] = MAX_BALANCE
        adjustment_count = len(self.room.adjustments)
        reply = self.admin_action('adjust_balances', mode='grant', scope='customers',
                                  amount=1, reason='Overflow check')
        self.assertEqual(reply['status'], 'failed')
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 100)
        self.assertEqual(self.room.people[self.bob['id']]['balance'], MAX_BALANCE)
        self.assertEqual(len(self.room.adjustments), adjustment_count)

    def test_queued_reset_with_present_humans_starts_full_gathering_after_result(self):
        self.open_round()
        self.bid(self.alice, 10)
        self.admin_action('reset_room')
        self.finish_round()
        self.assertEqual(self.room.generation, 2)
        self.assertEqual(self.room.phase, 'gathering')
        self.assertIsNone(self.room.round)
        self.assertEqual(self.room.deadline, self.now + 10000)
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 90)
        self.assertEqual(len(self.room.results), 1)

    def test_return_after_empty_result_starts_next_introduction_before_grace_expires(self):
        self.open_round()
        self.bid(self.alice, 5)
        self.presence(self.alice, False)
        self.presence(self.bob, False)
        self.room.tick()
        for _ in range(3):
            self.now = self.room.deadline
            self.room.tick()
        self.assertEqual(self.room.phase, 'waiting')
        self.assertLess(self.now, self.room.empty_deadline)
        self.presence(self.alice)
        self.assertEqual(self.room.phase, 'introduction')
        self.assertEqual(self.room.round['item']['slug'], 'unobtainium')
        self.assertIsNone(self.room.empty_deadline)
        self.assertEqual(self.room.deadline, self.now + 6000)

    def test_settings_apply_to_next_round_without_repricing_or_refilling(self):
        self.open_round()
        original = deepcopy(self.room.round['settings'])
        deadline = self.room.deadline
        self.admin_action('settings', settings_revision=2,
                          settings={'opening': 15, 'increment': 10, 'bid_seconds': 30,
                                    'difficulty': 'hard'})
        self.assertEqual(self.room.round['settings'], original)
        self.assertEqual(self.room.deadline, deadline)
        self.assertEqual(self.room.people['npc:1']['balance'], 100)
        self.error('stale_settings', self.admin_action, 'settings', settings_revision=2,
                   settings={'opening': 20})
        self.finish_round()
        self.assertEqual(self.room.round['opening'], 15)
        self.assertEqual(self.room.round['increment'], 10)
        self.assertEqual(self.room.round['settings']['bid_seconds'], 30)

    def test_empty_room_drains_and_sleep_reset_preserves_balances_and_seats(self):
        self.open_round()
        self.bid(self.alice, 20)
        seat = self.room.people[self.alice['id']]['seat']
        self.presence(self.alice, False)
        self.presence(self.bob, False)
        self.room.tick()
        self.now = self.room.deadline
        self.room.tick()
        self.assertEqual(self.room.results[0]['outcome'], 'sold')
        for _ in range(2):
            self.now = self.room.deadline
            self.room.tick()
        self.assertEqual(self.room.phase, 'waiting')
        self.now = self.room.empty_deadline
        self.room.tick()
        self.assertEqual(self.room.phase, 'sleeping')
        self.now = self.room.deadline
        self.room.tick()
        self.assertEqual(self.room.phase, 'waiting')
        self.assertEqual(self.room.generation, 2)
        self.presence(self.alice)
        self.assertEqual(self.room.phase, 'gathering')
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 80)
        self.assertEqual(self.room.people[self.alice['id']]['seat'], seat)
        self.assertEqual(len(self.room.get_winnings(self.alice)), 1)

    def test_return_during_sleep_uses_brief_gathering_without_reset(self):
        self.presence(self.alice)
        self.presence(self.alice, False)
        self.room.tick()
        self.now = self.room.empty_deadline
        self.room.tick()
        self.assertEqual(self.room.phase, 'sleeping')
        generation = self.room.generation
        self.presence(self.alice)
        self.assertEqual(self.room.phase, 'gathering')
        self.assertEqual(self.room.deadline, self.now + 3000)
        self.assertEqual(self.room.generation, generation)

    def test_empty_introduction_cannot_open_bidding_and_pause_survives_room_reset(self):
        self.presence(self.alice)
        self.now = self.room.deadline
        self.room.tick()
        self.assertEqual(self.room.phase, 'introduction')
        self.presence(self.alice, False)
        self.now = self.room.deadline
        self.room.tick()
        self.assertEqual(self.room.phase, 'introduction')
        self.assertIsNone(self.room.round['bid_deadline'])
        self.now = self.room.empty_deadline
        self.room.tick()
        self.assertEqual(self.room.phase, 'sleeping')
        self.admin_action('pause')
        self.assertTrue(self.room.paused)
        self.admin_action('reset_room')
        self.presence(self.alice)
        self.assertEqual(self.room.phase, 'waiting')
        self.assertTrue(self.room.paused)
        self.admin_action('resume')
        self.assertEqual(self.room.phase, 'gathering')

    def test_presence_deduplicates_tabs_and_isolates_login_sessions(self):
        self.presence(self.alice)
        self.presence(self.alice, tab='test-tab-0002')
        self.presence(self.alice, session='session-two')
        self.presence(self.alice, False)
        self.presence(self.alice, False, tab='test-tab-0002')
        state = self.room.get_room_state(self.alice)
        self.assertEqual(sum(r['id'] == self.alice['id'] for r in state['roster']), 1)
        self.assertTrue(next(r for r in state['roster'] if r['id'] == self.alice['id'])['present'])
        self.now += 15000
        self.assertFalse(next(r for r in self.room.get_room_state(self.alice)['roster']
                              if r['id'] == self.alice['id'])['present'])

    def test_presence_limit_is_bounded_and_expired_leases_release_capacity(self):
        for index in range(512):
            self.presence(self.alice, tab=f'bounded-tab-{index:04d}')
        error = self.error('too_many_tabs', self.presence, self.alice, tab='one-more-tab')
        self.assertEqual(error.status, 429)
        self.assertEqual(len(self.room.leases), 512)
        self.now += 15000
        self.presence(self.alice, tab='one-more-tab')
        self.assertEqual(len(self.room.leases), 1)

    def test_get_state_does_not_advance_or_register_and_hides_other_balances(self):
        self.open_round()
        self.now = self.room.deadline + 1000
        before = deepcopy({k: v for k, v in vars(self.room).items() if k not in ('lock', 'clock')})
        state = self.room.get_room_state(actor(3))
        after = {k: v for k, v in vars(self.room).items() if k not in ('lock', 'clock')}
        self.assertEqual(before, after)
        self.assertEqual(state['phase'], 'bidding')
        self.assertNotIn('admin', state)
        self.assertTrue(all('balance' not in row for row in state['roster']))
        self.assertNotIn('npc_next_at', state['round'])
        state['settings']['opening'] = 999
        self.assertEqual(self.room.settings['opening'], 5)
        self.assertTrue(all('balance' in row for row in self.room.get_room_state(self.admin)['roster']))

    def test_customer_cannot_forge_host_actions_and_restricted_actor_cannot_bid(self):
        self.open_round()
        self.error('forbidden', self.action, self.alice, 'reset_room', is_admin=True)
        self.admin_action('restrict', actor_id=self.alice['id'], restricted=True)
        self.error('not_present', self.bid, self.alice, 5)
        self.assertEqual(self.room.generation, 1)

    def test_npc_policy_counts_accounts_and_snapshots_difficulty(self):
        for count, budget, ceiling, policy in [(0, 0, 20, 'no customer bidders'),
                                                (1, 3, 20, 'full difficulty'),
                                                (2, 2, 20, 'reduced offers'),
                                                (6, 1, 10, 'opening offers only')]:
            with self.subTest(customers=count):
                room = RehearsalRoom(ITEMS, clock=lambda: self.now)
                for number in range(1, count + 1):
                    person = actor(number)
                    for tab in ('crowd-tab-one', 'crowd-tab-two'):
                        room.update_presence(person, dict(tab_id=tab, visible=True, generation=1), 'login')
                room.update_presence(self.admin, dict(tab_id='admin-tab-one', visible=True,
                                                      generation=1), 'host-login')
                self.now = room.deadline
                room.update_presence(self.admin, dict(tab_id='admin-tab-one', visible=True,
                                                      generation=1), 'host-login')
                room.tick()
                self.assertEqual(room.round['npc_budget'], budget)
                self.assertEqual(room.round['npc_ceiling'], ceiling)
                self.assertEqual(room.round['npc_policy'], policy)

    def test_npcs_skip_empty_room_final_five_seconds_and_do_not_counter_each_other(self):
        self.admin_action('settings', settings_revision=2, settings={'difficulty': 'hard'})
        self.open_round()
        self.now += 2000
        self.room.tick()
        self.assertEqual(len(self.room.bids), 1)
        self.assertTrue(self.room.bids[0]['actor_id'].startswith('npc:'))
        self.now += 2000
        self.room.tick()
        self.assertEqual(len(self.room.bids), 1)
        self.bid(self.alice, 10)
        self.presence(self.alice, False)
        self.presence(self.bob, False)
        self.now += 2000
        self.room.tick()
        self.assertEqual(len(self.room.bids), 2)
        self.now = self.room.deadline - 5000
        self.presence(self.alice)
        self.room.tick()
        self.assertEqual(len(self.room.bids), 2)

    def test_difficulty_without_crowd_scaling_and_refill_are_explicit(self):
        for difficulty, budget, ceiling, allowance in [('off', 0, 0, 0), ('easy', 2, 10, 60),
                                                       ('normal', 3, 20, 100), ('hard', 4, 30, 150)]:
            with self.subTest(difficulty=difficulty):
                room = RehearsalRoom(ITEMS, clock=lambda: self.now)
                room.perform_action(self.admin, dict(action='settings', request_id='difficulty-001',
                    generation=1, settings_revision=1,
                    settings={'difficulty': difficulty, 'crowd_scaling': False}))
                for number in range(1, 7):
                    room.update_presence(actor(number), dict(tab_id='customer-tab', visible=True,
                                                            generation=1), 'login')
                self.now = room.deadline
                room.tick()
                self.assertEqual(room.round['npc_budget'], budget)
                self.assertEqual(room.round['npc_ceiling'], ceiling)
                self.assertEqual(room.people['npc:1']['balance'], 100)
                payload = dict(action='adjust_balances', request_id='npc-refill-001', generation=1,
                               mode='npc_refill', scope='npcs', reason='Explicit refill')
                if difficulty == 'off':
                    self.error('invalid_input', room.perform_action, self.admin, payload)
                else:
                    room.perform_action(self.admin, payload)
                    self.assertEqual(room.people['npc:1']['balance'], allowance)
                    self.assertEqual(room.people[self.alice['id']]['balance'], 100)


class BackendBoundaryTests(unittest.TestCase):
    def test_sql_handoff_fails_closed_for_every_operation(self):
        calls = [(sql_backend.get_room_state, (actor(),)),
                 (sql_backend.update_presence, (actor(), {}, 'session')),
                 (sql_backend.perform_action, (actor(), {})),
                 (sql_backend.place_bid, (actor(), {})),
                 (sql_backend.settle_round, (1, 'operation-id')),
                 (sql_backend.advance_round, (1, 1, 'operation-id')),
                 (sql_backend.adjust_auction_balances, (actor(), {})),
                 (sql_backend.tick, ()), (sql_backend.get_winnings, (actor(),)),
                 (sql_backend.owned_image, (actor(), 1))]
        for function, args in calls:
            with self.subTest(operation=function.__name__), self.assertRaises(AuctionError) as caught:
                function(*args)
            self.assertEqual(caught.exception.code, 'sql_not_implemented')
            self.assertEqual(caught.exception.status, 503)

    def test_backend_configuration_rejects_production_simulation_sql_and_bad_launcher(self):
        for mode, production, launcher in [('rehearsal', True, '1'),
                                             ('sql', False, '1'), ('sql', True, '1'),
                                             ('rehearsal', False, '0'), ('typo', False, '1')]:
            app = Flask(__name__)
            app.config['PRODUCTION'] = production
            with self.subTest(mode=mode, production=production, launcher=launcher), patch.dict(
                    os.environ, AUCTION_BACKEND=mode, GRUK_REHEARSAL_LAUNCHER=launcher):
                with self.assertRaises(ValueError):
                    configure_auction(app)
                self.assertNotIn('auction_backend', app.extensions)


if __name__ == '__main__':
    unittest.main()
