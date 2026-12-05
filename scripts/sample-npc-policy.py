"""Sample the production NPC policy without SQL, accounts or a second auction engine.

These distributions describe policy choices, not predicted sale prices or win rates.
"""
import argparse
import json
from pathlib import Path
import random
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gruk.auction import npc_policy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--samples', type=int, default=200)
    parser.add_argument('--seed', type=int, default=304)
    parser.add_argument('--difficulty', choices=['off', 'easy', 'normal', 'hard'], default='hard')
    args = parser.parse_args()
    if not 1 <= args.samples <= 10000:
        parser.error('Use 1–10000 samples')
    random.seed(args.seed)
    rows = []
    for tier in npc_policy.INTEREST:
        policies = [npc_policy.policy(tier, args.difficulty) for _ in range(args.samples)]
        rule = policies[0]
        caps = [npc_policy.spending_limits(['npc'], p['npc_ceiling'], tier)['npc'] for p in policies]
        delays = [p['npc_delay_ms'] for p in policies]
        bands = []
        for ratio in (.25, .65, .95):
            amount = max(5, int(rule['npc_ceiling'] * ratio // 5) * 5)
            accepted = [amount <= rule['npc_ceiling'] and npc_policy.accepts_offer(
                amount, rule['npc_ceiling'], rule['npc_chances']) for _ in policies]
            bands.append(dict(offer=amount, acceptance_pct=round(100 * sum(accepted) / args.samples, 1)))
        raises = [npc_policy.raise_amount(10, 5, cap, tier, True, args.difficulty)
                  for cap in caps if cap >= 10]
        rows.append(dict(tier=tier, ceiling=rule['npc_ceiling'], opportunities=rule['npc_budget'],
                         personal_cap=dict(min=min(caps), median=median(caps), max=max(caps)),
                         delay_ms=dict(min=min(delays), median=median(delays), max=max(delays)),
                         quiet_ms=rule['npc_quiet_ms'], karr_chance=rule['karr_chance'],
                         offer_samples=bands, median_raise_from_five=median(raises)-5 if raises else None))
    print(json.dumps(dict(samples=args.samples, seed=args.seed, difficulty=args.difficulty,
                         scope='Shared policy only; SQL tests cover attendance, funding, counters and settlement.',
                         results=rows), indent=2))


if __name__ == '__main__':
    main()
