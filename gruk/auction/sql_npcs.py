"""Saved NPC opportunities and funds; every writer holds the event room lock."""
from datetime import timedelta
import json
from math import ceil
from random import random

from gruk.auction import npc_policy


def one(cursor, query, *args):
    cursor.execute(query, *args)
    row = cursor.fetchone()
    return dict(zip((col[0] for col in cursor.description), row)) if row else None


def create_round(cursor, room, round_id, item, online, now):
    settings, event = room['rules'], room['eventId']
    if settings['difficulty'] == 'off':
        return
    policy = npc_policy.policy(item.get('npc_interest', 'low'), settings['difficulty'])
    npcs = list(cursor.execute('''SELECT npcId,balance FROM auction_npc_participant
        WHERE eventId=? AND isEligible=1 AND npcId<=7 ORDER BY npcId''', event))
    humans = list(cursor.execute('''SELECT p.customerId,c.isAdmin,p.balance FROM auction_participant p
        JOIN customer c ON c.customerId=p.customerId WHERE p.eventId=?''', event))
    count = sum(not admin and balance >= settings['opening'] for id_, admin, balance in humans if id_ in online)
    if not count and any(admin for id_, admin, _ in humans if id_ in online):
        count = 1
    ceiling, budget = policy['npc_ceiling'], policy['npc_budget']
    label = 'full difficulty'
    if not count:
        budget, label = 0, 'no customer bidders or host'
    elif settings['crowd_scaling']:
        if count >= 6 and len(npcs) <= len(online):
            if policy['npc_interest'] == 'highest':
                budget, label = min(budget, 4), 'limited Grail counters'
            else:
                ceiling, budget, label = min(ceiling, 10), min(budget, 1), 'opening offers only'
        elif count >= 2:
            budget, label = max(0, budget - 1), 'reduced offers'
    karr_cap = 150 if settings['difficulty'] == 'hard' and count else 0
    karr_budget = (1 if settings['crowd_scaling'] and count >= 6 else 2) if karr_cap else 0
    cursor.execute('''INSERT INTO auction_npc_round(eventId,roundId,interest,policy,ceiling,budget,
        delayMs,quietMs,chanceLow,chanceMiddle,chanceHigh,karrChance,karrCeiling,karrBudget)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''', event, round_id, policy['npc_interest'], label, ceiling, budget,
        policy['npc_delay_ms'], policy['npc_quiet_ms'], *policy['npc_chances'], policy['karr_chance'], karr_cap, karr_budget)
    caps = npc_policy.spending_limits([row[0] for row in npcs], ceiling if budget else 0, policy['npc_interest'])
    for npc, cap in caps.items():
        cursor.execute('INSERT INTO auction_npc_cap(eventId,roundId,npcId,ceiling) VALUES (?,?,?,?)',
                       event, round_id, npc, cap)
    changes = [(npc, balance, max(caps[npc], karr_cap if npc == 6 else 0)) for npc, balance in npcs
               if settings['npc_round_funding'] and balance < max(caps[npc], karr_cap if npc == 6 else 0)]
    if changes:
        batch = cursor.execute('''INSERT INTO auction_adjustment_batch(eventId,roundId,source,operationKey,
            mode,amount,reason,status,acceptedAt,appliedAt) OUTPUT INSERTED.batchId
            VALUES (?,?,'npc_funding',?,'top_up',0,'Automatic NPC round funding','applied',?,?)''',
            event, round_id, str(round_id), now, now).fetchone()[0]
        for npc, before, after in changes:
            cursor.execute('''UPDATE auction_npc_participant SET balance=? WHERE eventId=? AND npcId=?''', after, event, npc)
            cursor.execute('''INSERT INTO auction_adjustment_row(eventId,batchId,npcId,targetBalance,beforeBalance,afterBalance)
                VALUES (?,?,?,?,?,?)''', event, batch, npc, after, before, after)


def start_bidding(cursor, round_id, now):
    cursor.execute('UPDATE auction_npc_round SET nextAt=DATEADD(millisecond,delayMs,?) WHERE roundId=?', now, round_id)


def clear_pending(cursor, round_id):
    cursor.execute('''UPDATE auction_npc_round SET triggerBidId=NULL,pendingAmount=NULL,pendingDue=NULL
        WHERE roundId=?''', round_id)


def human_bid(cursor, lot, amount, bid_id, deadline, rules, now):
    policy = one(cursor, 'SELECT * FROM auction_npc_round WHERE roundId=?', lot['roundId'])
    if not policy:
        return
    cursor.execute('''UPDATE auction_npc_round SET lastBidAt=?,triggerBidId=NULL,pendingAmount=NULL,pendingDue=NULL
        WHERE roundId=?''', now, lot['roundId'])
    if (not lot['offer'] or amount - lot['offer'] < max(20, lot['offer'] / 2)
            or not policy['karrCeiling'] or policy['karrCounters'] >= policy['karrBudget']):
        return
    karr = one(cursor, 'SELECT balance,isEligible,karrReadyAt FROM auction_npc_participant WHERE eventId=? AND npcId=6', lot['eventId'])
    offer = ceil((amount + max(20, amount / 2, rules['increment'])) / 5) * 5
    due = now + timedelta(milliseconds=4500)
    if (not karr['isEligible'] or (karr['karrReadyAt'] and now < karr['karrReadyAt'])
            or offer > min(policy['karrCeiling'], karr['balance'])
            or due >= deadline - timedelta(milliseconds=policy['quietMs'])):
        return
    # This decision commits with the human bid and its receipt. Retries cannot reroll it.
    if random() < float(policy['karrChance']):
        cursor.execute('''UPDATE auction_npc_round SET triggerBidId=?,pendingAmount=?,pendingDue=? WHERE roundId=?''',
                       bid_id, offer, due, lot['roundId'])


def accept(cursor, lot, npc, amount, request_id, now):
    cursor.execute('''INSERT INTO auction_bid(eventId,roundId,npcId,amount,requestId,acceptedAt)
        VALUES (?,?,?,?,?,?)''', lot['eventId'], lot['roundId'], npc['npcId'], amount, request_id, now)
    cursor.execute('''UPDATE auction_round SET leaderId=NULL,leaderNpcId=?,leaderName=?,offer=? WHERE roundId=?''',
                   npc['npcId'], npc['name'], amount, lot['roundId'])
    cursor.execute('''UPDATE auction_npc_round SET lastBidAt=?,triggerBidId=NULL,pendingAmount=NULL,pendingDue=NULL
        WHERE roundId=?''', now, lot['roundId'])


def tick(cursor, lot, online, now, demo=False):
    policy = one(cursor, 'SELECT * FROM auction_npc_round WHERE roundId=?', lot['roundId'])
    if not policy:
        return False
    if not npc_policy.can_react(lot, policy['lastBidAt'], now, demo):
        return False
    if not online or now >= lot['bidDeadline'] - timedelta(milliseconds=policy['quietMs']):
        if policy['pendingDue']:
            clear_pending(cursor, lot['roundId'])
            return True
        return False
    cursor.execute('''SELECT n.npcId,n.name,n.balance,n.isEligible,n.karrReadyAt,COALESCE(c.ceiling,0) AS ceiling
        FROM auction_npc_participant n LEFT JOIN auction_npc_cap c ON c.eventId=n.eventId AND c.npcId=n.npcId AND c.roundId=?
        WHERE n.eventId=? AND n.npcId<=7 ORDER BY n.npcId''', lot['roundId'], lot['eventId'])
    names = [col[0] for col in cursor.description]
    npcs = {row[0]: dict(zip(names, row)) for row in cursor.fetchall()}
    if lot['leaderNpcId'] and sum(bool(n['isEligible']) for n in npcs.values()) <= len(online):
        return False
    changed = False
    if policy['pendingDue']:
        if now < policy['pendingDue']:
            return False
        clear_pending(cursor, lot['roundId'])
        changed = True
        karr = npcs[6]
        # A missed counter expires after one second; recovery never fires old surprises.
        if (now < policy['pendingDue'] + timedelta(seconds=1) and karr['isEligible']
                and (not karr['karrReadyAt'] or now >= karr['karrReadyAt'])
                and policy['karrCounters'] < policy['karrBudget']
                and policy['pendingAmount'] <= min(policy['karrCeiling'], karr['balance'])):
            accept(cursor, lot, karr, policy['pendingAmount'], f'karr:{lot["roundId"]}:{policy["triggerBidId"]}', now)
            cursor.execute('''UPDATE auction_npc_round SET karrCounters=karrCounters+1,
                nextAt=DATEADD(millisecond,delayMs,?) WHERE roundId=?''', now, lot['roundId'])
            cursor.execute('UPDATE auction_npc_participant SET karrReadyAt=? WHERE eventId=? AND npcId=6',
                           now + timedelta(seconds=8), lot['eventId'])
            return True
    if (policy['attempts'] >= policy['budget'] or not policy['nextAt'] or now < policy['nextAt']
            or (policy['policy'] == 'opening offers only' and lot['offer'])):
        return changed
    delay = timedelta(milliseconds=policy['delayMs'])
    if policy['lastBidAt'] and now < policy['lastBidAt'] + delay:
        return changed
    # Skip stale opportunities after a pause/restart. Never catch up in a burst.
    missed = int((now - policy['nextAt']) / delay)
    consumed = min(policy['budget'], policy['attempts'] + max(1, missed))
    cursor.execute('UPDATE auction_npc_round SET attempts=?,nextAt=? WHERE roundId=?',
                   consumed, now + delay, lot['roundId'])
    if missed:
        return True
    rules = json.loads(lot['settingsSnapshot'])
    minimum = lot['offer'] + rules['increment'] if lot['offer'] else rules['opening']
    offset = (lot['roundId'] + policy['attempts'] - 1) % 7
    order = [(offset + step) % 7 + 1 for step in range(7)]
    npc = next((npcs[id_] for id_ in order if id_ in npcs and npcs[id_]['isEligible']
                and id_ != lot['leaderNpcId'] and minimum <= min(npcs[id_]['ceiling'], npcs[id_]['balance'])), None)
    if npc:
        cap = min(npc['ceiling'], npc['balance'])
        chances = [float(policy[key]) for key in ('chanceLow', 'chanceMiddle', 'chanceHigh')]
        if npc_policy.accepts_offer(minimum, cap, chances):
            amount = npc_policy.raise_amount(minimum, rules['increment'], cap, policy['interest'], bool(lot['offer']), rules['difficulty'])
            accept(cursor, lot, npc, amount, f'npc:{lot["roundId"]}:{consumed}', now)
    return True


def diagnostics(cursor, round_id):
    row = one(cursor, 'SELECT * FROM auction_npc_round WHERE roundId=?', round_id)
    if not row:
        return {}
    return dict(npc_interest=row['interest'], npc_ceiling=row['ceiling'], npc_budget=row['budget'],
                npc_policy=row['policy'], npc_attempts=row['attempts'], karr_counters=row['karrCounters'],
                karr_budget=row['karrBudget'], karr_ceiling=row['karrCeiling'])
