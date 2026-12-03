"""Small purses are common; large patron gifts are deliberately rare."""
from random import choices, randrange


# Band weights, not individual-amount weights. Admin bounds clip these bands.
GIFT_BANDS = ((5, 80, 58), (85, 150, 24), (155, 250, 12), (255, 500, 6))
PITY_BALANCE = 20


def gift_amount(minimum, maximum):
    """Called once per scheduled visit with validated five-ear bounds."""
    bands = [(max(minimum, low), min(maximum, high), weight)
             for low, high, weight in GIFT_BANDS if low <= maximum and high >= minimum]
    low, high, _ = choices(bands, weights=[band[2] for band in bands], k=1)[0]
    return randrange(low, high + 1, 5)
