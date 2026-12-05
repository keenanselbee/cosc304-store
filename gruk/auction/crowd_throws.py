"""Cosmetic sale reactions selected once by the room, never by individual viewers."""
from random import choice, choices, randint, random

# Tenths of scene percentages. Keep the complete prop above the first bench,
# or within the narrow central aisle; wall panels avoid banners and braziers.
STAGE_ZONES = ((310, 355, 380, 385), (650, 680, 380, 385), (790, 820, 380, 385))
AISLE_ZONE = (490, 510, 435, 480)
WALL_ZONES = ((130, 180, 210, 300), (810, 860, 210, 255),
              (410, 440, 225, 280), (640, 652, 308, 328))
# The right curtain target sits beside the brazier, below the banner, away from the item.


def point_in(zone):
    left, right, top, bottom = zone
    return randint(left, right) / 10, randint(top, bottom) / 10


def reaction_weight(cue_id, actor_id):
    # Match auction-audience.js's stable sad/teary/angry/furious icon selection.
    seed = 0
    for char in f'{cue_id}:{actor_id}':
        seed = (seed * 31 + ord(char)) & 0xffffffff
    return (1, 1, 4, 7)[seed % 4]


def choose_throwers(candidates, count, cue_id):
    pool = list(candidates)
    selected = []
    for _ in range(min(count, len(pool))):
        weights = [reaction_weight(cue_id, id_) for id_ in pool]
        roll = random() * sum(weights)
        for index, weight in enumerate(weights):
            roll -= weight
            if roll < 0:
                selected.append(pool.pop(index))
                break
    return selected


def plan_throws(people, present, bidder_ids, winner_id, enabled=True, cue_id=''):
    if not enabled or not winner_id:
        return []
    candidates = sorted(id_ for id_ in set(bidder_ids)
                        if id_ != winner_id and id_ in people
                        and people[id_]['kind'] != 'admin'
                        and people[id_]['eligible'] and people[id_]['seat'] >= 0
                        and (people[id_]['kind'] == 'npc' or id_ in present))
    if not candidates or random() >= .45:
        return []
    ceiling = 7 if len(candidates) <= 7 else 10 if len(candidates) <= 14 else 14
    ceiling = min(len(candidates), ceiling)
    weights = [30, 24, 18, 12, 8, 5, 3, 3, 2, 2, 2, 1, 1, 1][:ceiling]
    count = min(ceiling, choices(range(1, ceiling + 1), weights=weights)[0])
    group_size = 1 if count <= 7 else 2
    plan = []
    wall_zones = []
    for index, id_ in enumerate(choose_throwers(candidates, count, cue_id)):
        prop = choice(['boot', 'tomato', 'cabbage', 'parchment', 'mug'])
        surface = 'floor'
        x, y = point_in(AISLE_ZONE if random() < .35 else choice(STAGE_ZONES))
        if prop == 'tomato' and random() < .65:
            # Cover both sides and curtains before repeating a panel this volley.
            if not wall_zones:
                wall_zones = list(WALL_ZONES)
            zone = choice(wall_zones)
            wall_zones.remove(zone)
            surface = 'wall'
            x, y = point_in(zone)
        residue = dict(id=f'{cue_id}:debris:{index}', cue_id=cue_id,
                       prop='tomato-stain' if prop == 'tomato' else prop,
                       surface=surface, x=x, y=y, rotation=randint(-35, 35),
                       width=randint(20, 28) / 10, flip=choice([-1, 1]))
        plan.append(dict(actor_id=id_, prop=prop, residue=residue,
                         delay_ms=200 + (index // group_size) * 25, flight_ms=700, target_x=x, target_y=y,
                         spin=choice([-1, 1])))
    return plan
