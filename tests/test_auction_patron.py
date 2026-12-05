"""Private recovery gifts use the same authoritative, locked round clock as bids."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import unittest
import random
from unittest.mock import patch

from gruk.auction.contracts import AuctionError, DEFAULT_SETTINGS, validate_settings, MAX_BALANCE, patron_probability
from gruk.auction.rehearsal import RehearsalRoom
from gruk.auction.patron import gift_amount
from test_auction_rehearsal import ITEMS, actor


class PatronTests(unittest.TestCase):
    def setUp(self):
        roll = patch('gruk.auction.rehearsal.patron_roll', return_value=0)
        roll.start()
        self.addCleanup(roll.stop)
        self.now = 1000000
        self.room = RehearsalRoom(ITEMS, clock=lambda: self.now)
        self.alice, self.bob, self.admin = actor(balance=10), actor(2, balance=200), actor(99, balance=200, admin=True)
        self.room.settings.update(difficulty='off', patron_chance=100, patron_min=55, patron_max=55)
        for person in (self.alice, self.bob, self.admin):
            self.present(person)

    def present(self, person):
        self.room.update_presence(person, dict(tab_id='patron-test-tab', visible=True,
                                  generation=self.room.generation), 'test-session')

    def results(self, outcome='unsold', winner=None):
        # Enter through the actual celebration -> results scheduler transition.
        self.room.round = dict(id=self.room.completed_rounds + 1, leader=None,
            settings=deepcopy(self.room.settings), item=deepcopy(ITEMS[0]),
            result=dict(outcome=outcome, winner_id=winner))
        self.room.phase, self.room.deadline = 'celebration', self.now
        self.room.tick()
        return self.room.round['patron_events'].get(self.alice['id'])

    def deliver(self, event):
        self.now = event['starts_at']
        self.room.tick()

    def test_midpoint_credit_is_private_atomic_and_duplicate_safe(self):
        event = self.results()
        self.assertEqual(event['amount'], 55)
        self.assertEqual(event['starts_at'], self.now + 3000)
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 10)
        self.assertIsNone(self.room.get_room_state(self.bob)['patron'])
        self.assertNotIn('patron_events', self.room.get_room_state(self.bob)['round'])
        self.now = event['starts_at'] - 1
        self.room.tick()
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 10)
        self.now += 1
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda _: self.room.tick(), range(20)))
        person = self.room.people[self.alice['id']]
        self.assertEqual((person['balance'], person['starting_ears']), (65, 10))
        self.assertEqual((event['before'], event['after'], event['status']), (10, 65, 'granted'))
        grants = [a for a in self.room.adjustments if a['mode'] == 'patron_gift']
        self.assertEqual(len(grants), 1)
        self.assertEqual(self.room.get_winnings(self.alice), [])

    def test_winner_excluded_but_vanished_and_other_winner_are_eligible(self):
        self.assertIsNone(self.results('sold', self.alice['id']))
        for outcome in ('vanished', 'unsold', 'sold'):
            self.assertIsNotNone(self.results(outcome, self.bob['id']))
        self.assertEqual(set(self.room.round['patron_events']), {self.alice['id']})

    def test_pity_cooldown_and_reset_do_not_reroll_or_replenish(self):
        self.room.settings['patron_chance'] = 70
        with patch('gruk.auction.rehearsal.patron_roll', return_value=.99) as roll:
            self.assertIsNone(self.results())
            for _ in range(5):
                self.room.get_room_state(self.alice)
                self.room.tick()
            self.assertEqual(roll.call_count, 1)
            self.assertIsNone(self.results())
            event = self.results()
            self.assertEqual(roll.call_count, 2)
        self.deliver(event)
        self.room._reset_room(self.now)
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 65)
        self.room.people[self.alice['id']]['balance'] = 0  # Simulate later spending.
        self.room.settings['patron_chance'] = 100
        self.assertIsNone(self.results())
        self.assertIsNone(self.results())
        self.assertIsNotNone(self.results())

    def test_rechecks_funds_presence_eligibility_and_window(self):
        for change in ('funds', 'away', 'restricted', 'expired'):
            with self.subTest(change=change):
                self.setUp()
                event = self.results()
                before = self.room.people[self.alice['id']]['balance']
                if change == 'funds':
                    self.room.people[self.alice['id']]['balance'] = 200
                    before = 200
                elif change == 'away':
                    self.room.leases = {k: v for k, v in self.room.leases.items() if k[0] != self.alice['id']}
                elif change == 'restricted':
                    self.room.people[self.alice['id']]['eligible'] = False
                self.now = event['ends_at'] if change == 'expired' else event['starts_at']
                self.room.tick()
                self.assertEqual(event['status'], 'cancelled')
                self.assertEqual(self.room.people[self.alice['id']]['balance'], before)

    def test_admin_test_is_authorized_retry_safe_and_server_selects_recipient(self):
        payload = dict(action='patron_test', request_id='patron-test-request', generation=self.room.generation,
                       actor_id=self.alice['id'], amount=99999)
        with self.assertRaises(AuctionError):
            self.room.perform_action(self.alice, payload)
        receipt = self.room.perform_action(self.admin, payload)
        self.assertEqual(receipt, self.room.perform_action(self.admin, payload))
        self.room.settings.update(patron_enabled=False, patron_chance=0)
        self.results('sold', self.admin['id'])
        self.assertTrue(self.room.people[self.admin['id']]['patron_test'])
        self.results()
        event = self.room.round['patron_events'][self.admin['id']]
        self.assertEqual(set(self.room.round['patron_events']), {self.admin['id']})
        self.deliver(event)
        self.assertEqual(self.room.people[self.admin['id']]['balance'], 255)
        retry = self.room.perform_action(self.admin, payload)
        self.assertEqual(receipt['status'], retry['status'])
        self.assertNotIn('patron_test', self.room.people[self.admin['id']])

    def test_disabled_settings_validation_and_test_overflow(self):
        for values in ({'patron_enabled': 1}, {'patron_chance': 101}, {'patron_min': 41},
                       {'patron_max': 30}, {'patron_cooldown': 0}, {'patron_min': True},
                       {'patron_threshold': 0}, {'patron_threshold': True}):
            with self.subTest(values=values), self.assertRaises(AuctionError):
                validate_settings(DEFAULT_SETTINGS, values)
        self.room.settings['patron_enabled'] = False
        self.assertIsNone(self.results())
        self.room.settings.update(patron_enabled=True, patron_chance=0)
        self.room.patron_history[self.alice['id']]['misses'] = 2
        self.assertIsNone(self.results())
        self.room.people[self.admin['id']].update(patron_test=True, balance=MAX_BALANCE)
        self.results()
        event = self.room.round['patron_events'][self.admin['id']]
        self.deliver(event)
        self.assertEqual(event['status'], 'cancelled')
        self.assertEqual(self.room.people[self.admin['id']]['balance'], MAX_BALANCE)

    def test_balance_curve_and_admin_threshold(self):
        for balance, expected in [(0, .95), (20, .855), (50, .7125), (100, .475),
                                  (150, .2375), (175, .11875), (200, 0), (1000, 0)]:
            self.assertAlmostEqual(patron_probability(balance, DEFAULT_SETTINGS), expected)
        settings = validate_settings(DEFAULT_SETTINGS, {'patron_threshold': 200, 'patron_chance': 80})
        self.assertAlmostEqual(patron_probability(100, settings), .4)
        self.assertEqual(patron_probability(200, settings), 0)

    def test_mid_balance_can_visit_but_does_not_accumulate_guaranteed_visits(self):
        self.room.settings['patron_chance'] = 95
        self.room.people[self.alice['id']]['balance'] = 100
        with patch('gruk.auction.rehearsal.patron_roll', return_value=.48):
            for _ in range(5):
                self.assertIsNone(self.results())
        self.assertEqual(self.room.patron_history[self.alice['id']]['misses'], 0)

        with patch('gruk.auction.rehearsal.patron_roll', return_value=.47):
            self.assertIsNotNone(self.results())
        self.room.patron_history[self.alice['id']]['misses'] = 2
        self.room.people[self.alice['id']]['balance'] = 199
        with patch('gruk.auction.rehearsal.patron_roll', return_value=.5):
            self.assertIsNone(self.results())
        self.assertEqual(self.room.patron_history[self.alice['id']]['misses'], 0)

    def test_large_gift_is_selected_once_and_survives_next_round_setting_edits(self):
        self.room.settings['patron_max'] = 400
        with patch('gruk.auction.rehearsal.gift_amount', return_value=400) as choose:
            event = self.results()
            self.room.settings['patron_max'] = 80
            for _ in range(5):
                self.room.get_room_state(self.alice)
                self.room.tick()
            self.deliver(event)
            self.room.tick()
            choose.assert_called_once_with(55, 400)
        self.assertEqual(event['amount'], 400)
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 410)

    def test_guarantee_includes_twenty_ears_but_not_twenty_one(self):
        for balance in (20, 21):
            with self.subTest(balance=balance):
                self.room.people[self.alice['id']]['balance'] = balance
                self.room.patron_history.clear()
                with patch('gruk.auction.rehearsal.patron_roll', return_value=.999):
                    self.assertIsNone(self.results())
                    self.assertIsNone(self.results())
                    self.assertEqual(self.results() is not None, balance == 20)


class PatronGiftTests(unittest.TestCase):
    def test_seeded_distribution_favours_small_gifts_with_rare_large_purses(self):
        state = random.getstate()
        self.addCleanup(random.setstate, state)
        random.seed(304)
        gifts = [gift_amount(40, 400) for _ in range(10000)]
        self.assertTrue(all(40 <= amount <= 400 and amount % 5 == 0 for amount in gifts))
        for low, high, expected in [(40, 80, .58), (85, 150, .24), (155, 250, .12), (255, 400, .06)]:
            frequency = sum(low <= amount <= high for amount in gifts) / len(gifts)
            self.assertAlmostEqual(frequency, expected, delta=.015)
        self.assertTrue(102 < sum(gifts) / len(gifts) < 112)

    def test_custom_bounds_and_fixed_amounts_are_respected(self):
        for low, high in [(40, 80), (80, 85), (100, 300), (255, 400), (5, 500)]:
            with self.subTest(bounds=(low, high)):
                amounts = [gift_amount(low, high) for _ in range(100)]
                self.assertTrue(all(low <= amount <= high and amount % 5 == 0 for amount in amounts))
        for amount in (5, 55, 80, 85, 150, 155, 250, 255, 400, 500):
            self.assertEqual(gift_amount(amount, amount), amount)

    def test_top_band_can_reach_400_and_uses_only_in_range_bands(self):
        with patch('gruk.auction.patron.choices', side_effect=lambda bands, **kwargs: [bands[-1]]) as choose, \
                patch('gruk.auction.patron.randrange', side_effect=lambda low, stop, step: stop - 1):
            self.assertEqual(gift_amount(40, 400), 400)
            self.assertEqual(choose.call_args.kwargs['weights'], [58, 24, 12, 6])
            self.assertEqual(gift_amount(100, 200), 200)
            self.assertEqual(choose.call_args.kwargs['weights'], [24, 12])
