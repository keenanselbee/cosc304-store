"""Small item-interest presets; the room snapshots decisions before bidding."""
from math import ceil
from random import random, uniform
from datetime import timedelta
from hashlib import sha256


def can_react(lot, last_bid_at, now, demo=False):
    """Shared minimum reaction time, on top of each NPC's slower policy."""
    if not last_bid_at:
        return True
    if lot.get('leaderId'):
        delay = 1500
    elif demo:
        seed = f'{lot["roundId"]}:{last_bid_at.isoformat()}'
        delay = 1200 + int.from_bytes(sha256(seed.encode()).digest()[:4], 'big') % 601
    else:
        return True
    return now >= last_bid_at + timedelta(milliseconds=delay)

# Hard-mode ceilings/opportunities, price-band chances, delay range, Karr chance.
INTEREST = {
    'low': (30, 4, (.45, .25, .10), (3000, 4000), .15),
    'moderate': (90, 8, (.90, .65, .30), (2200, 3000), .35),
    'high': (170, 11, (.97, .80, .45), (1700, 2400), .50),
    'highest': (250, 15, (1, .95, .65), (1300, 2000), .50),
}


def policy(tier, difficulty):
    ceiling, offers, chances, delay, karr_chance = INTEREST[tier]
    scale, patience, extra_delay = {
        'off': (0, 0, 0), 'easy': (1 / 3, .5, 2000),
        'normal': (2 / 3, .75, 1000), 'hard': (1, 1, 0),
    }[difficulty]
    return dict(npc_interest=tier, npc_ceiling=int(ceiling * scale // 5) * 5,
                npc_budget=ceil(offers * patience),
                npc_chances=[chance * {'off': 0, 'easy': .6, 'normal': .8, 'hard': 1}[difficulty]
                             for chance in chances],
                npc_delay_ms=round(uniform(*delay)) + extra_delay,
                npc_quiet_ms=2000 if tier == 'highest' else 5000,
                karr_chance=karr_chance)


def spending_limits(ids, ceiling, tier='low'):
    """Choose once per round, never infer limits from a player's private balance."""
    floor = {'low': .8, 'moderate': 2 / 3, 'high': .7, 'highest': .72}[tier]
    return {id_: min(ceiling, ceil(ceiling * uniform(floor, 1) / 5) * 5) for id_ in ids}


def accepts_offer(amount, ceiling, chances):
    band = 0 if amount <= ceiling * .5 else 1 if amount <= ceiling * .8 else 2
    return random() < chances[band]


def raise_amount(minimum, increment, ceiling, tier, has_leader, difficulty):
    # Larger offers express item interest, never the human's available funds.
    chance, low, high = {'low': (0, 5, 5), 'moderate': (.25, 10, 10),
                         'high': (.65, 10, 20), 'highest': (.85, 15, 30)}[tier]
    scale = {'off': 0, 'easy': 1 / 3, 'normal': 2 / 3, 'hard': 1}[difficulty]
    if has_leader and random() < chance * scale:
        raise_ = max(increment, round(uniform(low, high) * scale / 5) * 5)
        return min(ceiling, minimum + raise_ - increment)
    return minimum
