"""Small, run-scoped classroom cast using the existing non-login bid ledger.

All writers run under the auction room lock. Saved decisions cannot be replayed
by browser polls, extra tabs or scheduler restarts. These are fictional actors,
never customer accounts or a replay of classmates' private starting allowances.
"""
from datetime import timedelta
from hashlib import sha256
import json
from random import Random
from uuid import uuid4

from gruk.auction import sql_presentation, class_bonus, npc_policy

LINEUP = ('thundergrumble', 'ronni-the-witch', 'seven-wish-orbs',
          'necronomicon', 'wabbajack', 'astral-prism')
TIERS = {'dozens': (40, 60), 'hundreds': (200, 400), 'lost-count': (400, 1000)}
# Names and preferred artwork positions from the lecture; tiers are approximations.
FEATURED = [
    ('ug', '4-left-1', 'lost-count'), ('youkobe', '7-left-1', 'lost-count'),
    ('Rubee', '8-left-4', 'lost-count'), ('HK', '8-right-3', 'lost-count'),
    ('Zarkadaix', '7-right-5', 'lost-count'), ('dereklee', '2-left-1', 'hundreds'),
    ('Syshashaa', '5-left-3', 'hundreds'), ('AZ', '1-right-5', 'hundreds'),
    ('definitelynotanelf', '4-right-5', 'hundreds'), ('elf', '6-right-4', 'hundreds'),
    ('emma', '4-right-1', 'lost-count'), ('ProtoCode', '7-left-5', 'hundreds'),
    ('yoyoyoyoyyo', '6-right-1', 'hundreds'), ('thegloriouslarper', None, 'hundreds'),
    ('Karrnanaarn', '3-left-5', 'hundreds'), ('Ishshadaesh', '5-left-7', 'hundreds'),
    ('Yarti', '6-left-1', 'lost-count'), ('Drakbavaun', None, 'hundreds'),
    ('Denton', None, 'hundreds')]
EXTRAS = ('brb', '404', 'sam_2', 'earTax', 'justlooking', 'toast', 'mango', 'noRefunds',
          'alex', 'WHY', 'sleepy', 'potato', 'gg', 'lucky7', 'mint', 'keyboard',
          'oops', 'J', 'sparechange', 'maybe', 'red', 'paperclip', 'lastbid')
ROSTER = FEATURED + [(name, None, ('dozens', 'hundreds', 'lost-count')[i % 3])
                    for i, name in enumerate(EXTRAS)]
BY_ID = {i + 8: dict(name=name, visual_seat=seat, tier=tier)
         for i, (name, seat, tier) in enumerate(ROSTER)}


def rng(seed):
    return Random(int.from_bytes(sha256(seed.encode()).digest()[:8], 'big'))


def ms(now):
    return sql_presentation.milliseconds(now)


def start(cursor, room, now):
    state = sql_presentation.room_state(room)
    if state.get('class_crowd'):
        return
    seed = uuid4().hex
    for npc, profile in BY_ID.items():
        low, high = TIERS[profile['tier']]
        amount = rng(f'{seed}:{npc}').randint(low, high)
        cursor.execute('''IF EXISTS (SELECT 1 FROM auction_npc_participant WHERE eventId=? AND npcId=?)
            UPDATE auction_npc_participant SET startingEars=?,balance=?,isEligible=1 WHERE eventId=? AND npcId=?;
            ELSE INSERT INTO auction_npc_participant(eventId,npcId,name,seat,startingEars,balance)
                VALUES (?,?,?,?,?,?);''', room['eventId'], npc, amount, amount, room['eventId'], npc,
                       room['eventId'], npc, profile['name'], npc - 1, amount, amount)
    state['class_crowd'] = dict(seed=seed, joined=[], arrived={}, started=ms(now), stage=0,
                              stage_at=ms(now), next_join=ms(now) + 600,
                              next_bid=ms(now) + 2000, attempts=0)
    sql_presentation.save_room(cursor, room, state)


def tick(cursor, room, lot, online, now):
    if not room['rules'].get('demo_mode') or not online or room['paused']:
        return False
    start(cursor, room, now)
    granted_bonus = class_bonus.grant(cursor, room['eventId'], now=now)
    state = sql_presentation.room_state(room)
    crowd = state['class_crowd']
    clock = ms(now)
    slug = json.loads(lot['itemSnapshot'])['slug'] if lot else 'thundergrumble'
    stage = LINEUP.index(slug) if slug in LINEUP else 0
    dirty = granted_bonus
    if stage > crowd['stage']:
        crowd.update(stage=stage, stage_at=clock)
        dirty = True
    # Stage counts include seven regular NPCs and the real, seated customers.
    real = cursor.execute('''SELECT COUNT(*) FROM auction_participant p JOIN customer c
        ON c.customerId=p.customerId WHERE p.eventId=? AND c.isAdmin=0 AND EXISTS
        (SELECT 1 FROM auction_presence a WHERE a.eventId=p.eventId AND a.customerId=p.customerId
            AND a.expiresAt>?)''', room['eventId'], now).fetchone()[0]
    target = min((12, 20, 28, 35, 42, 42)[crowd['stage']], max(0, 50 - 7 - real))
    if len(crowd['joined']) < target and clock >= crowd['next_join']:
        npc = 8 + len(crowd['joined'])
        crowd['joined'].append(npc)
        crowd['arrived'][str(npc)] = clock
        # First twelve arrive in roughly ten seconds; later groups take longer.
        delay = rng(f'{crowd["seed"]}:join:{npc}').randint(650, 950) if npc < 20 else 1800
        crowd['next_join'] = clock + delay
        dirty = True
    # The bid ledger also exists when ordinary NPC difficulty is off.
    last_bid = cursor.execute('''SELECT TOP (1) acceptedAt FROM auction_bid
        WHERE roundId=? ORDER BY bidId DESC''', lot['roundId']).fetchone() if lot and room['phase'] == 'bidding' else None
    if (lot and room['phase'] == 'bidding' and clock >= crowd['next_bid'] and now < lot['bidDeadline']
            and npc_policy.can_react(lot, last_bid[0] if last_bid else None, now, demo=True)):
        random = rng(f'{crowd["seed"]}:{lot["roundId"]}:{crowd["attempts"]}')
        crowd['attempts'] += 1
        crowd['next_bid'] = clock + random.randint(1200, 1800)
        dirty = True
        # One opportunity per tick, no catch-up burst after a restart or pause.
        if random.random() < .9 and now >= lot['bidStartedAt'] + timedelta(seconds=2):
            rules = json.loads(lot['settingsSnapshot'])
            minimum = lot['offer'] + rules['increment'] if lot['offer'] else rules['opening']
            candidates = []
            for npc, balance, eligible in cursor.execute('''SELECT npcId,balance,isEligible
                    FROM auction_npc_participant WHERE eventId=? AND npcId>=8''', room['eventId']):
                if npc not in crowd['joined'] or npc == lot['leaderNpcId'] or not eligible:
                    continue
                if clock < crowd['arrived'][str(npc)] + 2000:
                    continue
                cap = min(balance, int(rng(f'{crowd["seed"]}:{lot["roundId"]}:cap:{npc}').uniform(.45, .95)
                                       * TIERS[BY_ID[npc]['tier']][1]))
                if minimum <= cap:
                    candidates.append((npc, cap))
            if candidates:
                npc, cap = random.choice(candidates)
                extra = 0
                if lot['offer']:
                    raises = (25, 50, 100, 200) if random.random() < .04 else (0, 0, 5, 5, 10)
                    extra = random.choice(raises)
                amount = minimum + min(extra, max(0, (cap - minimum) // 5 * 5))
                deadline = min(lot['hardDeadline'], max(lot['bidDeadline'],
                    now + timedelta(seconds=rules['bid_extension_seconds'])))
                cursor.execute('''INSERT INTO auction_bid(eventId,roundId,npcId,amount,requestId,acceptedAt)
                    VALUES (?,?,?,?,?,?)''', room['eventId'], lot['roundId'], npc, amount,
                    f'class:{lot["roundId"]}:{crowd["attempts"]}', now)
                cursor.execute('''UPDATE auction_round SET leaderId=NULL,leaderNpcId=?,leaderName=?,offer=?,
                    bidDeadline=? WHERE roundId=?''', npc, BY_ID[npc]['name'], amount, deadline, lot['roundId'])
                cursor.execute('UPDATE auction_room SET deadline=? WHERE eventId=?', deadline, room['eventId'])
                cursor.execute('''UPDATE auction_npc_round SET lastBidAt=?,triggerBidId=NULL,
                    pendingAmount=NULL,pendingDue=NULL WHERE roundId=?''', now, lot['roundId'])
    if dirty:
        sql_presentation.save_room(cursor, room, state)
    return dirty
