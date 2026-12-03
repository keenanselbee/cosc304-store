"""Cosmetic sale reactions selected once by the room, never by individual viewers."""
from random import choice, choices, randint, random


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
    if not candidates or random() >= .35:
        return []
    ceiling = 7 if len(candidates) <= 7 else 10 if len(candidates) <= 14 else 14
    ceiling = min(len(candidates), ceiling)
    weights = [30, 24, 18, 12, 8, 5, 3, 3, 2, 2, 2, 1, 1, 1][:ceiling]
    count = min(ceiling, choices(range(1, ceiling + 1), weights=weights)[0])
    group_size = 1 if count <= 7 else 2
    plan = []
    for index, id_ in enumerate(choose_throwers(candidates, count, cue_id)):
        prop = choice(['boot', 'tomato', 'cabbage', 'parchment', 'mug'])
        surface, x, y = 'floor', randint(18, 82), randint(39, 41)
        if prop == 'tomato' and random() < .25:
            # Empty curtain panels and side stonework, away from signs and flames.
            left, right, top, bottom = choice([(29, 33, 24, 29), (64, 68, 24, 29),
                                               (17, 21, 23, 28), (76, 80, 23, 28)])
            surface, x, y = 'wall', randint(left, right), randint(top, bottom)
        elif prop == 'tomato' and 40 <= x <= 50:
            surface, y = 'desk', randint(34, 37)
        residue = dict(id=f'{cue_id}:debris:{index}', cue_id=cue_id,
                       prop='tomato-stain' if prop == 'tomato' else prop,
                       surface=surface, x=x, y=y, rotation=randint(-35, 35),
                       width=randint(20, 28) / 10, flip=choice([-1, 1]))
        plan.append(dict(actor_id=id_, prop=prop, residue=residue,
                         delay_ms=200 + (index // group_size) * 25, flight_ms=700, target_x=x, target_y=y,
                         spin=choice([-1, 1])))
    return plan
