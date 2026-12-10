"""Pure patron probabilities and gift distribution; SQL tests cover delivery."""
import random
import unittest
from unittest.mock import patch
from gruk.auction.contracts import DEFAULT_SETTINGS, validate_settings, patron_probability
from gruk.auction.patron import gift_amount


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

    def test_balance_curve_and_admin_threshold(self):
        for balance, expected in [(0, .95), (20, .855), (50, .7125), (100, .475),
                                  (150, .2375), (175, .11875), (200, 0), (1000, 0)]:
            self.assertAlmostEqual(patron_probability(balance, DEFAULT_SETTINGS), expected)
        settings = validate_settings(DEFAULT_SETTINGS, {'patron_threshold': 200, 'patron_chance': 80})
        self.assertAlmostEqual(patron_probability(100, settings), .4)
        self.assertEqual(patron_probability(200, settings), 0)

    def test_demo_doubles_curve_under_400_and_caps_at_one(self):
        settings = dict(DEFAULT_SETTINGS, demo_mode=True)
        for balance, expected in [(0,1),(100,1),(200,.95),(300,.475),(399,.00475),(400,0),(1000,0)]:
            self.assertAlmostEqual(patron_probability(balance, settings), expected)
        self.assertEqual(patron_probability(10, dict(settings, patron_chance=0)), 0)
        self.assertEqual(DEFAULT_SETTINGS['patron_threshold'], 200)
