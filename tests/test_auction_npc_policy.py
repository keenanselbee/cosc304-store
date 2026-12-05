"""Item interest varies willingness without silently targeting player wealth."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from gruk.auction import npc_policy
from gruk.database.auction_catalogue import CATALOGUE, load_catalogue


class NpcPolicyTests(unittest.TestCase):
    def test_catalogue_assigns_each_item_and_rejects_unknown_tiers(self):
        items = load_catalogue()
        actual = {item['slug']: item['npc_interest'] for item in items}
        self.assertEqual(actual, {'thundergrumble': 'high', 'affectionate-cube': 'low',
            'seven-wish-orbs': 'high', 'holy-grail': 'highest', 'ronni-the-witch': 'moderate',
            'unobtainium': 'moderate', 'devil-fruit': 'moderate', 'necronomicon': 'low',
            'big-friendly-greeting-device': 'high', 'wabbajack': 'moderate', 'astral-prism': 'high'})
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'items.json'
            for value in ('unknown', [], True):
                data = json.loads(CATALOGUE.read_text(encoding='utf-8'))
                data[0]['npc_interest'] = value
                path.write_text(json.dumps(data), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'NPC item interest'):
                    load_catalogue(path)

    def test_price_bands_reduce_interest_and_grail_is_most_competitive(self):
        with patch('gruk.auction.npc_policy.random', return_value=.85):
            high = npc_policy.policy('high', 'hard')
            grail = npc_policy.policy('highest', 'hard')
            self.assertTrue(npc_policy.accepts_offer(50, 100, high['npc_chances']))
            self.assertFalse(npc_policy.accepts_offer(75, 100, high['npc_chances']))
            self.assertTrue(npc_policy.accepts_offer(90, 125, grail['npc_chances']))
            self.assertFalse(npc_policy.accepts_offer(125, 125, grail['npc_chances']))

    def test_difficulty_limits_timing_and_personal_caps_stay_bounded(self):
        for tier in npc_policy.INTEREST:
            hard = npc_policy.policy(tier, 'hard')
            normal = npc_policy.policy(tier, 'normal')
            easy = npc_policy.policy(tier, 'easy')
            off = npc_policy.policy(tier, 'off')
            self.assertLess(easy['npc_ceiling'], normal['npc_ceiling'])
            self.assertLess(normal['npc_ceiling'], hard['npc_ceiling'])
            self.assertLessEqual(easy['npc_budget'], normal['npc_budget'])
            self.assertLessEqual(normal['npc_budget'], hard['npc_budget'])
            self.assertEqual((off['npc_ceiling'], off['npc_budget']), (0, 0))
            limits = npc_policy.spending_limits(range(100), hard['npc_ceiling'])
            self.assertTrue(all(hard['npc_ceiling'] * .8 <= limit <= hard['npc_ceiling']
                                and limit % 5 == 0 for limit in limits.values()))

    def test_occasional_larger_raise_respects_minimum_and_limit(self):
        with patch('gruk.auction.npc_policy.random', return_value=0), \
                patch('gruk.auction.npc_policy.uniform', side_effect=lambda low, high: high):
            self.assertEqual(npc_policy.raise_amount(10, 5, 170, 'high', True, 'hard'), 25)
            self.assertEqual(npc_policy.raise_amount(10, 5, 30, 'low', True, 'hard'), 10)
            self.assertEqual(npc_policy.raise_amount(5, 5, 250, 'highest', False, 'hard'), 5)
            self.assertEqual(npc_policy.raise_amount(245, 5, 250, 'highest', True, 'hard'), 250)
            self.assertEqual(npc_policy.raise_amount(25, 40, 250, 'highest', True, 'hard'), 25)
            self.assertEqual(npc_policy.raise_amount(10, 5, 80, 'highest', True, 'easy'), 15)

    def test_grail_and_popular_limits_cover_the_planned_ranges(self):
        for tier, low, high in [('moderate', 60, 90), ('high', 120, 170), ('highest', 180, 250)]:
            limits = npc_policy.spending_limits(range(100), high, tier)
            self.assertTrue(all(low <= amount <= high and amount % 5 == 0 for amount in limits.values()))
