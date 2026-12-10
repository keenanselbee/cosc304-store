"""Small shared validation vocabulary; the SQL implementation uses these shapes."""
from copy import deepcopy


DEFAULT_SETTINGS = dict(opening=5, increment=5, bid_seconds=20,
                        bid_extension_seconds=5, bid_max_seconds=40,
                        gathering_seconds=10, intro_seconds=5, result_seconds=6,
                        celebration_seconds=3, grace_seconds=30, sleep_seconds=60,
                        difficulty='hard', crowd_scaling=True, npc_round_funding=True, auto_start=True,
                        crowd_throws=True, demo_mode=False,
                        patron_enabled=True, patron_chance=95, patron_threshold=200, patron_min=40, patron_max=400,
                        patron_cooldown=3)
SETTING_BOUNDS = dict(opening=(5, 10000), increment=(5, 10000), bid_seconds=(10, 60),
                      bid_extension_seconds=(0, 10), bid_max_seconds=(10, 120),
                      gathering_seconds=(3, 30), intro_seconds=(3, 15),
                      result_seconds=(3, 15), celebration_seconds=(3, 10),
                      grace_seconds=(10, 120), sleep_seconds=(15, 300),
                      patron_chance=(0, 100), patron_threshold=(10, 1000), patron_min=(5, 500), patron_max=(5, 500),
                      patron_cooldown=(1, 20))
# Manual refill/reset amounts; per-round spending caps belong to npc_policy.
NPC_RESET_ALLOWANCES = {'off': 0, 'easy': 60, 'normal': 100, 'hard': 150}
MAX_BALANCE = 1000000


def patron_probability(balance, settings):
    """Linear recovery chance, with zero chance at/above the configured threshold."""
    threshold = 400 if settings.get('demo_mode') else settings['patron_threshold']
    multiplier = 2 if settings.get('demo_mode') else 1
    return min(1, multiplier * settings['patron_chance'] / 100 * max(0, 1 - balance / threshold))


class AuctionError(Exception):
    def __init__(self, code, message, status=409, retry_after=None, minimum=None):
        super().__init__(message)
        self.code, self.status, self.retry_after = code, status, retry_after
        self.minimum = minimum


def integer(value, low, high, label):
    if type(value) is not int or not low <= value <= high:
        raise AuctionError('invalid_input', f'{label} must be a whole number from {low} to {high}.', 422)
    return value


def validate_settings(existing, changes):
    if not isinstance(changes, dict) or not changes or set(changes) - set(DEFAULT_SETTINGS):
        raise AuctionError('invalid_settings', 'Choose supported auction settings.', 422)
    result = deepcopy(existing)
    for key, value in changes.items():
        if key in SETTING_BOUNDS:
            integer(value, *SETTING_BOUNDS[key], key.replace('_', ' '))
        elif key == 'difficulty':
            if not isinstance(value, str) or value not in NPC_RESET_ALLOWANCES:
                raise AuctionError('invalid_settings', 'Choose Off, Easy, Normal, or Hard.', 422)
        elif type(value) is not bool:
            raise AuctionError('invalid_settings', 'Switch values must be true or false.', 422)
        result[key] = value
    if result['bid_max_seconds'] < result['bid_seconds']:
        raise AuctionError('invalid_settings', 'Maximum bidding time must be at least the initial bidding time.', 422)
    if result['patron_min'] > result['patron_max'] or any(result[key] % 5 for key in ('patron_min', 'patron_max')):
        raise AuctionError('invalid_settings', 'Patron gifts need an ordered range in multiples of five ears.', 422)
    return result


def request_identity(value):
    # UUIDs are convenient, but the contract also permits opaque bounded IDs.
    if not isinstance(value, str) or not 8 <= len(value) <= 80 or not all(
            char.isascii() and (char.isalnum() or char in '-_') for char in value):
        raise AuctionError('invalid_request', 'Use a fresh request identifier.', 422)
    return value
