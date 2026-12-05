"""Shared cosmetic plans never change settlement or depend on the viewing client."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from gruk.auction.crowd_throws import (plan_throws, reaction_weight, choose_throwers,
                                       STAGE_ZONES, AISLE_ZONE, WALL_ZONES)
from gruk.auction.contracts import AuctionError, DEFAULT_SETTINGS, validate_settings
from gruk.auction.rehearsal import RehearsalRoom


class CrowdThrowTests(unittest.TestCase):
    def setUp(self):
        self.now = 1000000
        self.room = RehearsalRoom([dict(id=1, slug='test-item', name='Test item', image='', height=100)],
                                  clock=lambda: self.now)
        self.room.settings['difficulty'] = 'off'
        self.alice = dict(id='customer:1', name='Alice', balance=100, starting_ears=100, is_admin=False)
        self.bob = dict(self.alice, id='customer:2', name='Bob')
        self.admin = dict(self.alice, id='customer:99', name='Gruk', is_admin=True)
        for actor in (self.alice, self.bob, self.admin):
            self.room.update_presence(actor, dict(tab_id='throw-test-tab', visible=True, generation=1), 'session')
        self.room._new_round(self.now)
        self.now = self.room.deadline
        self.room.tick()

    def bid(self, actor, amount):
        self.room.perform_action(actor, dict(action='bid', generation=1, round_id=self.room.round['id'],
            request_id=f'throw-bid-{amount}', amount=amount))

    @patch('gruk.auction.crowd_throws.random', return_value=0)
    @patch('gruk.auction.crowd_throws.choices', return_value=[3])
    def test_only_present_seated_losers_can_throw_with_no_duplicates(self, *_):
        people = deepcopy(self.room.people)
        people['customer:3'] = dict(people[self.alice['id']], id='customer:3', seat=10)
        people['npc:2']['eligible'] = False
        bids = ['npc:1', 'npc:1', 'npc:2', 'customer:1', 'customer:2', 'customer:3', 'customer:99']
        plan = plan_throws(people, {'customer:1', 'customer:2', 'customer:99'}, bids, 'customer:2')
        self.assertEqual({entry['actor_id'] for entry in plan}, {'npc:1', 'customer:1'})
        self.assertEqual(len(plan), 2)
        self.assertTrue(all(entry['prop'] in ('boot', 'tomato', 'cabbage', 'parchment', 'mug') for entry in plan))
        self.assertTrue(all(550 + entry['delay_ms'] + entry['flight_ms'] + 400 <= 2300 for entry in plan))

    def test_disabled_unsold_no_losers_and_failed_roll_have_no_plan(self):
        args = (self.room.people, {'customer:1'}, ['npc:1'], 'customer:1')
        with patch('gruk.auction.crowd_throws.random') as roll:
            self.assertEqual(plan_throws(*args, enabled=False), [])
            self.assertEqual(plan_throws(*args[:3], None), [])
            self.assertEqual(plan_throws(*args[:2], ['customer:1'], 'customer:1'), [])
            roll.assert_not_called()
        with patch('gruk.auction.crowd_throws.random', return_value=.4499):
            self.assertEqual(len(plan_throws(*args)), 1)
        with patch('gruk.auction.crowd_throws.random', return_value=.45):
            self.assertEqual(plan_throws(*args), [])

    @patch('gruk.auction.crowd_throws.random', return_value=0)
    @patch('gruk.auction.crowd_throws.choices', side_effect=lambda options, weights: [options[-1]])
    def test_crowd_thresholds_limit_distinct_throwers_without_extending_the_sale(self, *_):
        for losers, expected in [(1, 1), (7, 7), (8, 8), (10, 10), (14, 10), (15, 14), (99, 14)]:
            with self.subTest(losers=losers):
                people = {str(i): dict(id=str(i), kind='customer', seat=i, eligible=True) for i in range(losers + 1)}
                plan = plan_throws(people, set(people), list(people), str(losers))
                self.assertEqual(len(plan), expected)
                self.assertEqual(len({entry['actor_id'] for entry in plan}), expected)
                self.assertTrue(all(200 <= entry['delay_ms'] <= 350 for entry in plan))
                self.assertTrue(all(13 <= entry['target_x'] <= 86 and 21 <= entry['target_y'] <= 48 for entry in plan))
                self.assertTrue(all(550 + entry['delay_ms'] + entry['flight_ms'] + 320 <= 2300 for entry in plan))

    @patch('gruk.auction.crowd_throws.choices', return_value=[7])
    def test_litter_avoids_benches_and_tomatoes_cover_distinct_wall_panels(self, _):
        args = (self.room.people, set(), [f'npc:{i}' for i in range(1, 8)], self.admin['id'])

        def inside(entry, zone):
            left, right, top, bottom = zone
            return left <= entry['target_x'] * 10 <= right and top <= entry['target_y'] * 10 <= bottom

        for roll, zones in [(0, [AISLE_ZONE]), (.4, STAGE_ZONES)]:
            with patch('gruk.auction.crowd_throws.random', return_value=roll), \
                 patch('gruk.auction.crowd_throws.choice', side_effect=lambda pool: 'boot' if 'boot' in pool else pool[0]):
                plan = plan_throws(*args)
            self.assertEqual(len(plan), 7)
            self.assertTrue(all(entry['residue']['surface'] == 'floor' and
                                any(inside(entry, zone) for zone in zones) for entry in plan))
        with patch('gruk.auction.crowd_throws.random', return_value=0), \
             patch('gruk.auction.crowd_throws.choice', side_effect=lambda pool: 'tomato' if 'tomato' in pool else pool[0]):
            plan = plan_throws(*args)
        self.assertTrue(all(entry['residue']['surface'] == 'wall' for entry in plan))
        self.assertEqual({next(i for i, zone in enumerate(WALL_ZONES) if inside(entry, zone))
                          for entry in plan[:4]}, set(range(4)))

    @patch('gruk.auction.crowd_throws.random', return_value=0)
    def test_saved_once_shared_by_viewers_without_changing_charge_or_schedule(self, _):
        self.bid(self.alice, 5)
        self.bid(self.bob, 10)
        before = self.room.people[self.alice['id']]['balance']
        with patch('gruk.auction.rehearsal.plan_throws', wraps=plan_throws) as choose:
            self.room._settle(self.now)
            result = deepcopy(self.room.round['result'])
            deadline = self.room.deadline
            for _ in range(4):
                self.room._settle(self.now)
                for actor in (self.alice, self.bob, self.admin):
                    self.assertEqual(self.room.get_room_state(actor)['round']['result'], result)
            choose.assert_called_once()
        self.assertEqual(result['crowd_throws'][0]['actor_id'], self.alice['id'])
        self.assertEqual(self.room.people[self.bob['id']]['balance'], 90)
        self.assertEqual(self.room.people[self.alice['id']]['balance'], before)
        self.assertEqual(self.room.deadline, deadline)
        self.assertEqual(self.room.results[0], result)
        self.assertEqual(result['post_sale_at'], result['settled_at'] + 3000)

    def test_angry_weights_match_browser_icons_and_selection_has_no_repeats(self):
        cue = '1:1:settled'
        people = ['npc:1', 'npc:2', 'npc:3', 'npc:4']
        # Browser hash indices are 1 (teary), 2 (angry), 3 (furious), 0 (sad).
        self.assertEqual([reaction_weight(cue, id_) for id_ in people], [1, 4, 7, 1])
        with patch('gruk.auction.crowd_throws.random', side_effect=[.1, .1, .1, 0]):
            self.assertEqual(choose_throwers(people, 7, cue), ['npc:2', 'npc:1', 'npc:3', 'npc:4'])

    @patch('gruk.auction.crowd_throws.random', return_value=0)
    @patch('gruk.auction.crowd_throws.choices', return_value=[7])
    def test_clutter_is_bounded_shared_and_expires_after_the_following_round(self, *_):
        def finish():
            for index in range(1, 8):
                self.room._bid(self.room.people[f'npc:{index}'], index * 5, self.now, f'npc-{index}')
            self.room._bid(self.room.people[self.admin['id']], 40, self.now, 'host')
            self.room._settle(self.now)
        finish()
        first = self.room.get_room_state(self.alice)['stage_clutter']
        self.assertEqual(len(first), 7)
        self.assertEqual(first, self.room.get_room_state(self.bob)['stage_clutter'])
        self.assertTrue(all(self.now < entry['visible_at'] < self.now + 3000 for entry in first))
        self.room._settle(self.now)
        self.assertEqual(self.room.get_room_state(self.alice)['stage_clutter'], first)
        self.room._new_round(self.now)
        self.assertEqual(self.room.get_room_state(self.alice)['stage_clutter'], first)
        self.now = self.room.deadline
        self.room.tick()
        finish()
        both = self.room.get_room_state(self.alice)['stage_clutter']
        self.assertEqual(len(both), 14)
        self.assertEqual(len({entry['id'] for entry in both}), 14)
        self.room._new_round(self.now)
        self.assertEqual(self.room.get_room_state(self.alice)['stage_clutter'], both[7:])
        self.now = self.room.deadline
        self.room.tick()
        self.room._settle(self.now)  # Unsold still retires the prior round's clutter.
        self.room._new_round(self.now)
        self.assertEqual(self.room.get_room_state(self.alice)['stage_clutter'], [])
        seed = self.room.appearance_seed
        self.room._reset_room(self.now)
        self.assertEqual(self.room.get_room_state(self.alice)['stage_clutter'], [])
        self.assertEqual(self.room.appearance_seed, seed)
        self.assertNotEqual(RehearsalRoom(self.room.items).appearance_seed, seed)

    @patch('gruk.auction.crowd_throws.random', return_value=0)
    def test_toggle_applies_next_round_and_vanished_offer_can_still_provoke_losers(self, _):
        self.room.round['item']['slug'] = 'unobtainium'
        self.room.settings['crowd_throws'] = False
        self.bid(self.alice, 5)
        self.bid(self.bob, 10)
        self.room._settle(self.now)
        self.assertTrue(self.room.round['result']['crowd_throws'])
        self.assertEqual(self.room.round['result']['charge'], 0)
        self.assertEqual(self.room.people[self.bob['id']]['balance'], 100)
        self.room._new_round(self.now)
        self.assertFalse(self.room.round['settings']['crowd_throws'])
        with self.assertRaises(AuctionError):
            validate_settings(DEFAULT_SETTINGS, {'crowd_throws': 1})
