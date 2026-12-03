"""Repeatable price-tuning exercise against RehearsalRoom; no database or HTTP.

Run with PYTHONPATH=. python scripts/simulate-auction-npcs.py --runs 200.
Synthetic funded bidders are a tuning model, not a prediction of class behavior.
"""
import argparse
import json
import random
from statistics import median

from gruk.auction.rehearsal import RehearsalRoom


def simulate(tier, scenario, seed, difficulty):
    random.seed(seed)
    now = 1000000
    item = dict(id=1, slug='tuning-item', name='Tuning item', image='', height=100, npc_interest=tier)
    room = RehearsalRoom([item], clock=lambda: now)
    room.settings.update(difficulty=difficulty, patron_enabled=False)
    humans = [dict(id=f'customer:{i}', name=f'Test {i}', balance=350,
                   starting_ears=350, is_admin=False)
              for i in range(30 if scenario == 'classroom' else 1)]
    def presence():
        for person in humans:
            room.update_presence(person, dict(tab_id='simulation-tab', visible=True,
                                 generation=room.generation), 'simulation-session')
    presence()
    room._new_round(now)
    now = room.deadline
    presence()
    room.tick()
    start = now
    human_next = now + 1200
    observed_bid = None
    ceilings = {p['id']: random.randrange(100, 351, 5) if scenario == 'classroom'
                else 100 if scenario == 'solo_limited' else 350 for p in humans}
    for step in range(450):
        now += 100
        if step % 40 == 0:
            presence()
        room.tick()
        if room.phase != 'bidding':
            break
        latest = room.bids[-1]['id'] if room.bids else None
        if latest != observed_bid:
            observed_bid, human_next = latest, now + 1200
        if scenario != 'observer' and now >= human_next and now < room.deadline:
            leader = (room.round['leader'] or {}).get('id')
            amount = room.round['amount'] + 5 if leader else 5
            candidates = [p for p in humans if p['id'] != leader and amount <= ceilings[p['id']]]
            if candidates:
                person = random.choice(candidates)
                room.perform_action(person, dict(action='bid', request_id=f'simulation-{step:06d}',
                    generation=room.generation, round_id=room.round['id'], amount=amount))
                observed_bid = room.bids[-1]['id']
            human_next = now + 1200
    assert room.phase != 'bidding', 'Round exceeded the 40-second hard cap'
    assert now - start <= 40000
    leader = (room.round['leader'] or {}).get('id', '')
    return room.round['amount'], leader.startswith('npc:'), sum(b['actor_id'].startswith('npc:') for b in room.bids)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs', type=int, default=200)
    parser.add_argument('--difficulty', choices=['easy', 'normal', 'hard'], default='hard')
    parser.add_argument('--scenario', choices=['all', 'observer', 'solo', 'solo_limited', 'classroom'], default='all')
    args = parser.parse_args()
    if not 1 <= args.runs <= 2000:
        parser.error('--runs must be from 1 to 2000')
    rows = []
    for scenario in (('observer', 'solo', 'solo_limited', 'classroom') if args.scenario == 'all' else (args.scenario,)):
        for tier in ('low', 'moderate', 'high', 'highest'):
            outcomes = [simulate(tier, scenario, seed, args.difficulty) for seed in range(args.runs)]
            prices = sorted(p for p, _, _ in outcomes)
            rows.append(dict(scenario=scenario, tier=tier, p10=prices[int((len(prices)-1)*.1)],
                median=median(prices), p90=prices[int((len(prices)-1)*.9)],
                npc_win_pct=round(100*sum(n for _, n, _ in outcomes)/args.runs, 1),
                mean_npc_bids=round(sum(n for _, _, n in outcomes)/args.runs, 1)))
    print(json.dumps(dict(runs_per_case=args.runs, difficulty=args.difficulty,
        model='350-ear synthetic balances; humans counter by five after 1.2s; solo_limited stops at 100; classroom has 30 humans with private 100-350 caps',
        results=rows), indent=2))


if __name__ == '__main__':
    main()
