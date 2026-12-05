"""Pure crowd effect plans; SQL presentation tests cover saving and expiry."""
from copy import deepcopy
import unittest
from unittest.mock import patch
from gruk.auction.crowd_throws import (plan_throws, reaction_weight, choose_throwers,
                                       STAGE_ZONES, AISLE_ZONE, WALL_ZONES)


class CrowdThrowTests(unittest.TestCase):
    def setUp(self):
        self.alice = dict(id='customer:1')
        self.admin = dict(id='customer:99')
        self.people = {f'npc:{i}': dict(id=f'npc:{i}', kind='npc', seat=i, eligible=True)
                       for i in range(1, 8)}
        self.people.update({f'customer:{i}': dict(id=f'customer:{i}', kind='customer', seat=i+7, eligible=True)
                            for i in (1, 2)})
        self.people['customer:99'] = dict(id='customer:99', kind='admin', seat=-1, eligible=True)

    @patch('gruk.auction.crowd_throws.random', return_value=0)
    @patch('gruk.auction.crowd_throws.choices', return_value=[3])
    def test_only_present_seated_losers_can_throw_with_no_duplicates(self, *_):
        people = deepcopy(self.people)
        people['customer:3'] = dict(people[self.alice['id']], id='customer:3', seat=10)
        people['npc:2']['eligible'] = False
        bids = ['npc:1', 'npc:1', 'npc:2', 'customer:1', 'customer:2', 'customer:3', 'customer:99']
        plan = plan_throws(people, {'customer:1', 'customer:2', 'customer:99'}, bids, 'customer:2')
        self.assertEqual({entry['actor_id'] for entry in plan}, {'npc:1', 'customer:1'})
        self.assertEqual(len(plan), 2)
        self.assertTrue(all(entry['prop'] in ('boot', 'tomato', 'cabbage', 'parchment', 'mug') for entry in plan))
        self.assertTrue(all(550 + entry['delay_ms'] + entry['flight_ms'] + 400 <= 2300 for entry in plan))

    def test_disabled_unsold_no_losers_and_failed_roll_have_no_plan(self):
        args = (self.people, {'customer:1'}, ['npc:1'], 'customer:1')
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
        args = (self.people, set(), [f'npc:{i}' for i in range(1, 8)], self.admin['id'])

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

    def test_angry_weights_match_browser_icons_and_selection_has_no_repeats(self):
        cue = '1:1:settled'
        people = ['npc:1', 'npc:2', 'npc:3', 'npc:4']
        # Browser hash indices are 1 (teary), 2 (angry), 3 (furious), 0 (sad).
        self.assertEqual([reaction_weight(cue, id_) for id_ in people], [1, 4, 7, 1])
        with patch('gruk.auction.crowd_throws.random', side_effect=[.1, .1, .1, 0]):
            self.assertEqual(choose_throwers(people, 7, cue), ['npc:2', 'npc:1', 'npc:3', 'npc:4'])
