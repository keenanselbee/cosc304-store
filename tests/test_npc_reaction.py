from datetime import datetime, timedelta
import unittest
from gruk.auction.npc_policy import can_react


class NpcReactionTests(unittest.TestCase):
    def test_human_grace_applies_in_both_modes(self):
        stamp = datetime(2026, 12, 10)
        for demo in (False, True):
            self.assertFalse(can_react({'leaderId': 4}, stamp, stamp + timedelta(milliseconds=1499), demo))
            self.assertTrue(can_react({'leaderId': 4}, stamp, stamp + timedelta(milliseconds=1500), demo))

    def test_demo_spacing_is_shared_and_stable_without_speeding_normal_npcs(self):
        stamp = datetime(2026, 12, 10)
        lot = {'roundId': 3, 'leaderId': None}
        self.assertFalse(can_react(lot, stamp, stamp + timedelta(milliseconds=1199), True))
        self.assertTrue(can_react(lot, stamp, stamp + timedelta(milliseconds=1800), True))
        self.assertTrue(can_react(lot, stamp, stamp, False))
