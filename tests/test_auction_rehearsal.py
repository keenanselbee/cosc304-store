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
        # Deterministic ordinary bids; Karr's independent coin flip is patched per test.
        ordinary_roll = patch('gruk.auction.npc_policy.random', return_value=0)
        variation = patch('gruk.auction.npc_policy.uniform', side_effect=lambda low, high: high)
        ordinary_roll.start()
        variation.start()
        self.addCleanup(ordinary_roll.stop)
        self.addCleanup(variation.stop)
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

    def test_early_shared_bids_keep_submitted_amount_and_original_deadline(self):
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

    def test_human_extensions_are_capped_atomic_and_retry_safe(self):
        self.open_round()
        start = self.room.round['bid_started_at']
        self.assertEqual(self.room.deadline, start + 20000)
        self.assertEqual(self.room.round['hard_deadline'], start + 40000)
        self.now = start + 18000
        self.presence(self.alice)
        self.presence(self.bob)
        payload = dict(action='bid', request_id='extension-retry', generation=1, round_id=1, amount=5)
        with ThreadPoolExecutor(max_workers=3) as pool:
            replies = list(pool.map(lambda _: self.room.perform_action(self.alice, payload), range(3)))
        self.assertEqual(len({r['bid_id'] for r in replies}), 1)
        self.assertEqual(self.room.deadline, start + 23000)
        self.now = start + 22000
        self.room.perform_action(self.alice, payload)
        self.error('too_low', self.bid, self.bob, 5)
        self.assertEqual(self.room.deadline, start + 23000)
        for second, person, amount, close in [(22, self.bob, 10, 27), (26, self.alice, 15, 31),
                (30, self.bob, 20, 35), (34, self.alice, 25, 39), (38, self.bob, 30, 40),
                (39, self.alice, 35, 40)]:
            self.now = start + second * 1000
            self.presence(person)
            self.bid(person, amount)
            self.assertEqual(self.room.deadline, start + close * 1000)
            self.assertEqual(self.room.round['bid_started_at'], start)
        self.assertEqual(self.room.get_room_state(self.bob)['deadline'], start + 40000)
        self.now = start + 40000
        self.presence(self.bob)
        self.error('round_closed', self.bid, self.bob, 40)

    def test_npc_never_extends_and_admin_can_disable_extensions(self):
        self.admin_action('settings', settings_revision=self.room.settings_revision,
                          settings={'difficulty': 'hard', 'bid_extension_seconds': 10})
        self.open_round()
        deadline = self.room.deadline
        self.now = deadline - 6000
        self.room.tick()
        self.assertEqual(len(self.room.bids), 1)
        self.assertEqual(self.room.deadline, deadline)
        self.now = deadline - 4000
        self.presence(self.alice)
        self.room.tick()
        self.assertEqual(len(self.room.bids), 1)
        self.setUp()
        self.admin_action('settings', settings_revision=self.room.settings_revision,
                          settings={'bid_extension_seconds': 0})
        self.error('invalid_settings', self.admin_action, 'settings',
                   settings_revision=self.room.settings_revision,
                   settings={'bid_seconds': 50, 'bid_max_seconds': 40})
        self.open_round()
        deadline = self.room.deadline
        self.now = deadline - 1000
        self.presence(self.admin)
        self.bid(self.admin, 5)
        self.assertEqual(self.room.deadline, deadline)

    def test_dialogue_rotation_is_shared_and_persists_without_repeats(self):
        self.room.items = [dict(ITEMS[0], speaker='Book', lines=[
            dict(cue='reply', text='Opening reply.'),
            *[dict(cue='idle', text='Idle ' + letter) for letter in 'ABC'],
            dict(cue='sold', text='Only after sale.')])]
        self.open_round()
        heard = []
        for _ in range(6):
            self.now = self.room.round['dialogue_next_at']
            self.presence(self.alice)
            self.room.tick()
            self.assertEqual(self.room.round['dialogue']['kind'], 'reply')
            self.now = self.room.round['dialogue_next_at']
            self.presence(self.alice)
            self.room.tick()
            cue = deepcopy(self.room.round['dialogue'])
            self.assertEqual(cue['kind'], 'idle')
            heard.append(cue['text'])
            pool_before = deepcopy(self.room.dialogue_pools)
            self.assertEqual(self.room.get_room_state(self.alice)['round']['dialogue'],
                             self.room.get_room_state(self.bob)['round']['dialogue'])
            self.room.tick()
            self.assertEqual(self.room.round['dialogue'], cue)
            self.assertEqual(self.room.dialogue_pools, pool_before)
            self.finish_round()
            self.advance()
        self.assertEqual(len(set(heard[:3])), 3)
        self.assertEqual(len(set(heard[3:])), 3)
        self.assertNotEqual(heard[2], heard[3])
        pool_before = deepcopy(self.room.dialogue_pools)
        self.admin_action('reset_room')
        self.finish_round()
        self.assertEqual(self.room.dialogue_pools, pool_before)

    def test_skipped_dialogue_is_not_consumed_and_empty_room_stays_silent(self):
        self.room.items = [dict(ITEMS[0], lines=[dict(cue='idle', text='Long optional line ' * 9)])]
        self.open_round()
        self.now = self.room.deadline - 5500
        self.presence(self.alice)
        self.room.tick()
        self.assertIsNone(self.room.round['dialogue'])
        self.assertEqual(self.room.dialogue_pools['test-sword']['remaining'], [0])
        self.finish_round()
        self.advance()
        self.presence(self.alice, False)
        self.presence(self.bob, False)
        self.now = self.room.round['dialogue_next_at']
        self.room.tick()
        self.assertIsNone(self.room.round['dialogue'])
        self.assertEqual(self.room.dialogue_pools['test-sword']['remaining'], [0])

    def test_reply_then_idle_then_bid_reaction_keep_fixed_speaking_clock(self):
        self.room.items = [dict(ITEMS[0], lines=[dict(cue=cue, text=cue + ' line.')
                                               for cue in ('reply', 'idle', 'bid', 'sold')])]
        self.admin_action('settings', settings_revision=self.room.settings_revision,
                          settings={'bid_seconds': 30})
        self.open_round()
        self.bid(self.alice, 5)
        for kind in ('reply', 'idle', 'bid'):
            self.now = self.room.round['dialogue_next_at']
            self.presence(self.alice)
            self.room.tick()
            self.assertEqual(self.room.round['dialogue']['kind'], kind)
        cue = deepcopy(self.room.round['dialogue'])
        next_at = self.room.round['dialogue_next_at']
        self.now = next_at
        self.presence(self.alice)
        self.room.tick()
        self.assertEqual(self.room.round['dialogue'], cue)  # The sole idle line cannot repeat this round.
        self.assertEqual(self.room.dialogue_pools['test-sword']['remaining'], [1])
        self.assertNotIn('idle_indices_spoken', self.room.get_room_state(self.alice)['round'])
        self.now = self.room.deadline - 1000
        self.presence(self.bob)
        self.bid(self.bob, 10)
        self.assertEqual(self.room.round['dialogue'], cue)
        self.assertEqual(self.room.round['dialogue_next_at'], next_at)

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
        for slug, effect_seconds in [('test-sword', 6), ('unobtainium', 6),
                                     ('wabbajack', 8), ('seven-wish-orbs', 15)]:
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

    def test_closing_line_gets_reading_time_and_admin_can_extend_it(self):
        for slug, configured, expected in [('test-item', 3, 8), ('test-item', 10, 10),
                                            ('ronni-the-witch', 3, 7.5), ('ronni-the-witch', 10, 10)]:
            with self.subTest(slug=slug, celebration_seconds=configured):
                self.setUp()
                self.room.items[0]['slug'] = slug
                self.room.items[0]['lines'] = [dict(cue='sold', text='A longer closing line ' * 5)]
                self.admin_action('settings', settings_revision=self.room.settings_revision,
                                  settings={'celebration_seconds': configured})
                self.open_round()
                self.bid(self.alice, 5)
                self.advance()
                result = self.room.results[0]
                self.assertEqual(self.room.deadline, result['post_sale_at'] + expected * 1000)

    def test_unsold_comment_reserves_complete_voice_before_results_without_charging(self):
        line = 'Nobody? Fine. Gruk keeps mystery stick.'
        self.room.items[0]['unsold_comment'] = line
        self.open_round()
        with patch('gruk.auction.audio.voice_durations', return_value={line: 8250}):
            self.advance()
        result = self.room.round['result']
        self.assertEqual(result['unsold_comment_at'], result['settled_at'] + 3000)
        self.assertGreaterEqual(self.room.deadline - result['unsold_comment_at'], 8250)
        self.assertEqual((result['outcome'], result['charge']), ('unsold', 0))
        self.assertEqual(self.room.people[self.alice['id']]['balance'], self.alice['balance'])
        self.now = self.room.deadline - 1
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
                    self.assertEqual(self.room.deadline, result['settled_at'] + 3000)
                    self.now = self.room.deadline - 1
                    self.room.tick()
                    self.assertEqual(self.room.phase, 'celebration')
                    self.advance()
                    self.assertEqual(self.room.phase, 'results')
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
        # Leave partway through bidding so the sale/read/result intervals finish
        # before the independent 30-second empty-room grace period.
        self.now += 8000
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
        self.assertEqual(self.room.deadline, self.now + 5000)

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
        # The bidding and closing-line budgets now drain after the grace limit.
        # Settlement and results finish before sleep, with no extra waiting phase.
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
        for count, budget, ceiling, policy in [(0, 4, 30, 'full difficulty'),
                                                (1, 4, 30, 'full difficulty'),
                                                (2, 3, 30, 'reduced offers'),
                                                (6, 1, 10, 'opening offers only')]:
            with self.subTest(customers=count):
                room = RehearsalRoom(ITEMS, clock=lambda: self.now)
                self.assertEqual(room.settings['difficulty'], 'hard')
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
                self.assertEqual(room.round['karr_budget'], 1 if count >= 6 else 2)
                self.assertEqual(room.round['karr_ceiling'], 150)

    def test_npc_round_funding_tops_up_once_preserving_humans_and_winnings(self):
        self.open_karr_round()
        self.assertTrue(self.room.round['settings']['npc_round_funding'])
        self.bid(self.alice, 5)
        self.room._settle(self.now)
        results = deepcopy(self.room.results)
        humans = {key: deepcopy(person) for key, person in self.room.people.items()
                  if person['kind'] != 'npc'}
        for person in self.room.people.values():
            if person['kind'] == 'npc':
                person['balance'] = 0
        self.room.people['npc:2']['balance'] = 200  # Preserve explicit larger grants.
        self.room.people['npc:3']['eligible'] = False
        allowances = {key: person['starting_ears'] for key, person in self.room.people.items()}
        self.room._new_round(self.now)
        self.assertEqual(self.room.people['npc:1']['balance'], 30)
        self.assertEqual(self.room.people['npc:6']['balance'], 150)
        self.assertEqual(self.room.people['npc:2']['balance'], 200)
        self.assertEqual(self.room.people['npc:3']['balance'], 0)
        self.assertEqual(self.room.results, results)
        self.assertEqual({key: self.room.people[key] for key in humans}, humans)
        self.assertEqual({key: person['starting_ears'] for key, person in self.room.people.items()}, allowances)
        audit = self.room.adjustments[-1]
        self.assertEqual(audit['mode'], 'npc_round_funding')
        self.assertTrue(all(change['actor_id'].startswith('npc:') for change in audit['changes']))
        count = len(self.room.adjustments)
        self.room.people['npc:1']['balance'] = 0
        for _ in range(3):
            self.room.get_room_state(self.alice)
            self.room.tick()
        self.assertEqual(self.room.people['npc:1']['balance'], 0)
        self.assertEqual(len(self.room.adjustments), count)
        self.room._new_round(self.now)
        self.assertEqual(self.room.people['npc:1']['balance'], 30)
        self.assertEqual(self.room.people['npc:6']['balance'], 150)
        self.assertEqual(len(self.room.adjustments), count + 1)

    def test_npc_round_funding_toggle_and_crowd_caps_apply_next_round(self):
        self.open_karr_round()
        self.room.people['npc:1']['balance'] = 0
        self.admin_action('settings', settings_revision=self.room.settings_revision,
                          settings={'npc_round_funding': False})
        self.assertTrue(self.room.round['settings']['npc_round_funding'])
        self.room._new_round(self.now)
        self.assertEqual(self.room.people['npc:1']['balance'], 0)
        self.assertFalse(self.room.round['settings']['npc_round_funding'])
        self.admin_action('settings', settings_revision=self.room.settings_revision,
                          settings={'npc_round_funding': True})
        self.assertEqual(self.room.people['npc:1']['balance'], 0)
        for number in range(3, 7):
            self.presence(actor(number))
        self.room._new_round(self.now)
        self.assertEqual(self.room.people['npc:1']['balance'], 30)
        self.assertEqual(self.room.people['npc:6']['balance'], 150)
        for difficulty in ('off', 'easy', 'normal'):
            self.admin_action('settings', settings_revision=self.room.settings_revision,
                              settings={'difficulty': difficulty, 'crowd_scaling': False})
            self.room.people['npc:1']['balance'] = 0
            self.room.people['npc:6']['balance'] = 0
            self.room._new_round(self.now)
            target = {'off': 0, 'easy': 10, 'normal': 20}[difficulty]
            self.assertEqual(self.room.people['npc:1']['balance'], target)
            self.assertEqual(self.room.people['npc:6']['balance'], target)

    def test_item_interest_scales_limits_funding_and_snapshots_without_touching_humans(self):
        self.open_karr_round()
        for tier, ceiling, budget in [('low', 30, 3), ('moderate', 90, 7),
                                     ('high', 170, 10), ('highest', 250, 14)]:
            with self.subTest(tier=tier):
                self.room.items[0]['npc_interest'] = tier
                for person in self.room.people.values():
                    if person['kind'] == 'npc':
                        person['balance'] = 0
                self.room._new_round(self.now)
                self.assertEqual(self.room.round['npc_ceiling'], ceiling)
                self.assertEqual(self.room.round['npc_budget'], budget)
                self.assertEqual(self.room.people['npc:1']['balance'], ceiling)
                self.assertEqual(self.room.people['npc:6']['balance'], max(150, ceiling))
                self.assertEqual(self.room.people[self.alice['id']]['balance'], 100)
                self.room.items[0]['npc_interest'] = 'low'
                self.assertEqual(self.room.round['npc_interest'], tier)
                state = self.room.get_room_state(self.alice)
                self.assertNotIn('npc_limits', state['round'])
                self.assertNotIn('npc_chances', state['round'])

    def test_npc_rivals_recheck_live_headcount_including_host_and_deduplicate_tabs(self):
        self.room.items[0]['npc_interest'] = 'highest'
        self.open_karr_round()
        delay = self.room.round['npc_delay_ms']
        self.now += delay
        self.room.tick()
        self.assertEqual(len(self.room.bids), 1)
        for number in range(3, 7):
            self.presence(actor(number))
        self.presence(self.admin)  # Six customers plus Gruk = seven people.
        self.presence(self.admin, tab='another-host-tab')
        self.now += delay
        self.room.tick()
        self.assertEqual(len(self.room.bids), 1)
        self.presence(actor(6), False)  # Six people, seven NPCs: rivals resume.
        self.room.tick()
        self.assertEqual(len(self.room.bids), 2)
        self.assertNotEqual(self.room.bids[0]['actor_id'], self.room.bids[1]['actor_id'])
        self.assertEqual(self.room.round['npc_attempts'], 2)
        self.assertEqual(self.room.deadline, self.room.round['bid_started_at'] + 30000)
        self.room.people['npc:7']['eligible'] = False  # Six vs six also stops rivalry.
        self.now += delay
        self.room.tick()
        self.assertEqual(len(self.room.bids), 2)

    def test_failed_npc_interest_roll_consumes_one_opportunity_without_tick_rerolls(self):
        self.open_karr_round()
        self.now += self.room.round['npc_delay_ms']
        with patch('gruk.auction.npc_policy.random', return_value=.99) as roll:
            for _ in range(10):
                self.room.tick()
                self.room.get_room_state(self.alice)
            roll.assert_called_once()
            self.assertEqual(self.room.round['npc_attempts'], 1)
            self.assertEqual(self.room.bids, [])
            self.now += self.room.round['npc_delay_ms']
            self.room.tick()
            self.assertEqual(roll.call_count, 2)
            self.assertEqual(self.room.round['npc_attempts'], 2)

    def test_npc_selection_skips_restricted_or_unfunded_actors_and_obeys_shared_budget(self):
        self.open_karr_round()
        self.room.people['npc:1']['eligible'] = False
        self.room.people['npc:2']['balance'] = 0
        for _ in range(self.room.round['npc_budget'] + 1):
            self.now += self.room.round['npc_delay_ms']
            self.presence(self.alice)
            self.room.tick()
        self.assertEqual(self.room.bids[0]['actor_id'], 'npc:3')
        self.assertEqual(len(self.room.bids), self.room.round['npc_budget'])
        self.assertTrue(all(bid['amount'] <= self.room.round['npc_limits'][bid['actor_id']]
                            for bid in self.room.bids))

    def test_crowded_grail_keeps_four_counters_and_full_spending_caps(self):
        for count in (6, 7, 30):
            room = RehearsalRoom([dict(ITEMS[0], npc_interest='highest')], clock=lambda: self.now)
            for number in range(1, count + 1):
                room.update_presence(actor(number), dict(tab_id='single-tab', visible=True, generation=1), 'login')
            room._new_round(self.now)
            self.assertEqual(room.round['npc_budget'], 14 if count == 6 else 4)
            self.assertEqual(room.round['npc_ceiling'], 250)
            self.assertEqual(room.round['npc_policy'], 'reduced offers' if count == 6 else 'limited Grail counters')

    def test_grail_can_counter_inside_old_quiet_window_but_stops_two_seconds_before_close(self):
        self.room.items[0]['npc_interest'] = 'highest'
        self.open_karr_round()
        deadline = self.room.deadline
        self.now = deadline - 3000
        self.presence(self.alice)
        self.room.tick()
        self.assertEqual(len(self.room.bids), 1)
        self.assertEqual(self.room.deadline, deadline)
        self.now = deadline - 2000
        self.room.round['npc_next_at'] = self.now
        self.room.round['last_bid_at'] = None
        self.room.tick()
        self.assertEqual(len(self.room.bids), 1)

    def open_karr_round(self):
        self.admin_action('settings', settings_revision=2,
                          settings={'difficulty': 'hard', 'bid_seconds': 30, 'bid_max_seconds': 40})
        self.open_round()

    @patch('gruk.auction.rehearsal.random', return_value=.14)
    def test_karr_rolls_once_per_receipt_and_has_separate_delayed_counter_budget(self, roll):
        self.open_karr_round()
        self.bid(self.alice, 20)
        roll.assert_not_called()
        self.room.round['npc_attempts'] = self.room.round['npc_budget']
        payload = dict(action='bid', generation=self.room.generation, request_id='karr-trigger-once',
                       round_id=self.room.round['id'], amount=40)
        self.room.perform_action(self.bob, payload)
        self.room.perform_action(self.bob, payload)
        roll.assert_called_once()
        pending = deepcopy(self.room.round['karr_pending'])
        self.assertEqual(pending['amount'], 60)
        self.assertNotIn('karr_pending', self.room.get_room_state(self.alice)['round'])
        deadline = self.room.deadline
        ordinary = self.room.round['npc_attempts']
        self.now = pending['due'] - 1
        self.room.tick()
        self.assertEqual(self.room.round['leader']['id'], self.bob['id'])
        self.now += 1
        self.room.tick()
        self.assertEqual(self.room.round['leader']['id'], 'npc:6')
        self.assertEqual(self.room.round['amount'], 60)
        self.assertEqual(self.room.round['karr_counters'], 1)
        self.assertEqual(self.room.round['npc_attempts'], ordinary)
        self.assertEqual(self.room.people['npc:6']['balance'], 150)
        self.assertEqual(self.room.deadline, deadline)
        self.assertEqual(self.room.karr_ready_at, self.now + 8000)
        roll.assert_called_once()

    @patch('gruk.auction.rehearsal.random', return_value=.5)
    def test_karr_failed_coin_flip_is_not_rerolled_by_scheduler(self, roll):
        self.open_karr_round()
        self.room.round['npc_attempts'] = self.room.round['npc_budget']
        self.bid(self.alice, 20)
        self.bid(self.bob, 40)
        self.assertIsNone(self.room.round['karr_pending'])
        for _ in range(3):
            self.now += 1000
            self.room.tick()
        roll.assert_called_once()
        self.assertEqual(self.room.round['karr_counters'], 0)

    @patch('gruk.auction.rehearsal.random', return_value=0)
    def test_karr_cancels_response_when_price_changes_or_room_empties(self, roll):
        self.open_karr_round()
        self.bid(self.alice, 20)
        self.bid(self.bob, 40)
        self.assertIsNotNone(self.room.round['karr_pending'])
        self.bid(self.alice, 45)  # Ordinary newer bid cancels; no fresh coin flip.
        self.assertIsNone(self.room.round['karr_pending'])
        roll.assert_called_once()
        self.room.people['npc:6']['balance'] = 100
        self.bid(self.bob, 70)
        # 105 would exceed Karr's remaining 100 ears, so no speculative response.
        self.assertIsNone(self.room.round['karr_pending'])
        self.room.people['npc:6']['balance'] = 150
        self.room._plan_karr(self.now)
        self.assertIsNotNone(self.room.round['karr_pending'])
        self.presence(self.alice, False)
        self.presence(self.bob, False)
        self.room.tick()
        self.assertIsNone(self.room.round['karr_pending'])
        self.assertEqual(self.room.round['karr_counters'], 0)

    @patch('gruk.auction.rehearsal.random', return_value=0)
    def test_karr_respects_cooldown_quota_cap_and_last_five_seconds(self, roll):
        self.open_karr_round()
        self.bid(self.alice, 20)
        self.room.karr_ready_at = self.now + 1
        self.bid(self.bob, 40)
        roll.assert_not_called()
        self.now += 1
        self.room._plan_karr(self.now)
        self.assertIsNotNone(self.room.round['karr_pending'])
        self.room.round['karr_pending'] = None
        self.room.round['karr_counters'] = 2
        self.room._plan_karr(self.now)
        self.assertIsNone(self.room.round['karr_pending'])
        self.room.round['karr_counters'] = 0
        self.room.round['amount'] = 105
        self.room.people['npc:6']['balance'] = 1000
        self.room._plan_karr(self.now)  # 160 exceeds his 150-ear cap.
        self.assertIsNone(self.room.round['karr_pending'])
        self.room.round['amount'] = 40
        self.now = self.room.deadline - 9500
        self.room._plan_karr(self.now)  # Due exactly at the quiet-period boundary.
        self.assertIsNone(self.room.round['karr_pending'])
        roll.assert_called_once()

    def test_npcs_bid_with_host_only_but_stop_when_host_leaves(self):
        self.admin_action('settings', settings_revision=2, settings={'difficulty': 'hard'})
        self.presence(self.admin)
        self.presence(self.admin, tab='second-host-tab')
        for _ in range(2):
            self.now = self.room.deadline
            self.presence(self.admin)
            self.room.tick()
        self.assertEqual(self.room.phase, 'bidding')
        self.assertEqual(self.room.round['npc_budget'], 4)
        self.now += self.room.round['npc_delay_ms']
        self.room.tick()
        self.assertEqual(len(self.room.bids), 1)
        self.assertTrue(self.room.bids[-1]['actor_id'].startswith('npc:'))
        self.bid(self.admin, 10)
        self.presence(self.admin, False)
        self.presence(self.admin, False, tab='second-host-tab')
        self.now += self.room.round['npc_delay_ms']
        self.room.tick()
        self.assertEqual(len(self.room.bids), 2)
        self.presence(self.admin)
        self.room.tick()
        self.assertEqual(len(self.room.bids), 3)
        self.assertTrue(self.room.bids[-1]['actor_id'].startswith('npc:'))

    def test_result_keeps_all_bidders_beyond_recent_offer_window(self):
        self.open_round()
        for number in range(1, 13):
            person = actor(number)
            self.presence(person)
            self.bid(person, number * 5)
        self.admin_action('pause')
        self.finish_round()
        result = self.room.results[-1]
        self.assertEqual(set(result['bidder_ids']), {f'customer:{number}' for number in range(1, 13)})
        self.assertEqual(result['winner_id'], 'customer:12')
        self.assertNotIn(self.admin['id'], result['bidder_ids'])
        self.assertEqual(len(self.room.get_room_state(self.admin)['bids']), 10)

    def test_customers_without_opening_funds_do_not_enable_npcs_without_host(self):
        self.admin_action('settings', settings_revision=2, settings={'difficulty': 'hard'})
        self.presence(actor(1, balance=0))
        self.now = self.room.deadline
        self.room.tick()
        self.assertEqual(self.room.round['npc_budget'], 0)
        self.assertEqual(self.room.round['npc_policy'], 'no customer bidders or host')

    def test_npcs_counter_each_other_when_outnumbering_humans_but_obey_empty_and_quiet_rules(self):
        self.admin_action('settings', settings_revision=2, settings={'difficulty': 'hard'})
        self.open_round()
        self.now += self.room.round['npc_delay_ms']
        self.room.tick()
        self.assertEqual(len(self.room.bids), 1)
        self.assertTrue(self.room.bids[0]['actor_id'].startswith('npc:'))
        self.now += self.room.round['npc_delay_ms']
        self.room.tick()
        self.assertEqual(len(self.room.bids), 2)
        self.assertNotEqual(self.room.bids[0]['actor_id'], self.room.bids[1]['actor_id'])
        self.bid(self.alice, 15)
        self.presence(self.alice, False)
        self.presence(self.bob, False)
        self.now += 2000
        self.room.tick()
        self.assertEqual(len(self.room.bids), 3)
        self.now = self.room.deadline - 5000
        self.presence(self.alice)
        self.room.tick()
        self.assertEqual(len(self.room.bids), 3)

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
                self.assertEqual(room.round['karr_budget'], 2 if difficulty == 'hard' else 0)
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
                 (sql_backend.owned_image, (actor(), 1)),
                 (sql_backend.owned_deed, (actor(), 1))]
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
