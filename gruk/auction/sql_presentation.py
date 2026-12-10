"""Small shared presentation snapshots; callers hold the auction room write lock."""
from copy import deepcopy
from datetime import timedelta, timezone
import json
from math import ceil
from random import shuffle

from gruk.auction.audio import reading_ms, unsold_reading_ms
from gruk.auction.crowd_throws import plan_throws


def milliseconds(value):
    return int(value.replace(tzinfo=timezone.utc).timestamp() * 1000)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


def room_state(room):
    return json.loads(room['presentationState']) if room.get('presentationState') else dict(
        juice=dict(level=0, available=False), older=[], previous=[], current=[], pools={})


def save_room(cursor, room, state):
    snapshot = encode(state)
    cursor.execute('UPDATE auction_room SET presentationState=? WHERE eventId=?', snapshot, room['eventId'])
    room['presentationState'] = snapshot


def dialogue_state(lot):
    if lot.get('dialogueState'):
        return json.loads(lot['dialogueState'])
    item = json.loads(lot['itemSnapshot'])
    return dict(dialogue=None, count=0, idle_indices=[], bid_done=False,
                reply=next((i for i, line in enumerate(item.get('lines', [])) if line['cue'] == 'reply'), None))


def remember_item(state, slug, round_id=None):
    """Track displayed items, including previews replaced before bidding starts."""
    current = state.get('lineup_current', {})
    different = current.get('slug') != slug
    repeated = round_id is not None and current.get('round_id') not in (None, round_id)
    if current and (different or repeated):
        state['previous_item_slug'] = current['slug']
    # Starting a preview's round is the same display. A later round of that
    # same item is a repeat; retain its identity through pause/wake previews.
    state['lineup_current'] = dict(slug=slug,
        round_id=round_id if round_id is not None else None if different else current.get('round_id'))


def new_round(cursor, room, round_id, item):
    state = room_state(room)
    remember_item(state, item['slug'], round_id)
    state['older'] = state['previous']
    state['previous'], state['current'] = state['current'], []
    if state['juice']['available']:
        state['juice']['level'] += 1
        if state['juice']['level'] > 3:
            state['juice'] = dict(level=0, available=False)
    # Only current catalogue items need an idle rotation. This also bounds the
    # pool if an administrator later retires/replaces catalogue entries.
    slugs = {row[0] for row in cursor.execute('''SELECT i.slug FROM auction_event_item q
        JOIN auction_item i ON i.itemId=q.itemId WHERE q.eventId=?''', room['eventId'])}
    state['pools'] = {slug: pool for slug, pool in state['pools'].items() if slug in slugs}
    save_room(cursor, room, state)
    speech = dialogue_state(dict(itemSnapshot=encode(item)))
    cursor.execute('UPDATE auction_round SET dialogueState=? WHERE roundId=?', encode(speech), round_id)


def reset(cursor, room):
    state = room_state(room)
    state.pop('class_crowd', None)
    state.pop('demo_restart_pending', None)
    state.pop('demo_start_pending', None)
    state.pop('demo_preview', None)
    state.pop('next_item', None)
    state.pop('lineup_current', None)
    state.pop('previous_item_slug', None)
    state.update(juice=dict(level=0, available=False), older=[], previous=[], current=[], finale_queued=False)
    save_room(cursor, room, state)  # Preserve idle pools and the event's appearance seed.


def start_bidding(cursor, lot, now):
    item = json.loads(lot['itemSnapshot'])
    next_at = max(now + timedelta(seconds=6), lot['introStartedAt'] + timedelta(milliseconds=
        3500 + reading_ms(item.get('introduction', '')) + reading_ms(item.get('sales_pitch', ''))))
    cursor.execute('UPDATE auction_round SET dialogueNextAt=? WHERE roundId=?', next_at, lot['roundId'])


def speak(cursor, room, lot, now, online):
    """One eligible speaking turn, without changing the bidding deadline."""
    if not online:
        return False
    if lot['dialogueNextAt'] is None:
        # An already-open lot upgraded from the earlier schema has no speech clock.
        start_bidding(cursor, lot, now)
        return False
    if now < lot['dialogueNextAt'] or now >= lot['bidDeadline'] - timedelta(seconds=5):
        return False
    item, speech, state = json.loads(lot['itemSnapshot']), dialogue_state(lot), room_state(room)
    lines = item.get('lines', [])
    idle = [i for i, line in enumerate(lines) if line['cue'] == 'idle']
    index, kind = speech['reply'], 'reply'
    if index is None:
        if lot['offer'] and not speech['bid_done'] and (speech['idle_indices'] or not idle):
            index, kind = next((i for i, line in enumerate(lines) if line['cue'] == 'bid'), None), 'bid'
        if index is None and idle:
            signature = [[i, lines[i]['text']] for i in idle]
            pool = state['pools'].get(item['slug'])
            if not pool or pool['signature'] != signature:
                pool = dict(signature=signature, remaining=[], last=None)
                state['pools'][item['slug']] = pool
            if not pool['remaining']:
                pool['remaining'] = idle.copy()
                shuffle(pool['remaining'])
                if len(idle) > 1 and pool['remaining'][0] == pool['last']:
                    pool['remaining'][0], pool['remaining'][1] = pool['remaining'][1], pool['remaining'][0]
            # Save an unused choice even when it cannot fit this round. Polls,
            # retries and catalogue wrap cannot reroll or consume that choice.
            if encode(state) != room.get('presentationState'):
                save_room(cursor, room, state)
            index, kind = pool['remaining'][0], 'idle'
            if index in speech['idle_indices']:
                return False
    if index is None:
        return False
    line = lines[index]
    duration = reading_ms(line['text'])
    ends = now + timedelta(milliseconds=duration + 1000)
    if ends > lot['bidDeadline']:
        return False
    if kind == 'reply':
        speech['reply'] = None
    elif kind == 'idle':
        pool['remaining'].pop(0)
        pool['last'] = index
        speech['idle_indices'].append(index)
        save_room(cursor, room, state)
    else:
        speech['bid_done'] = True
    speech['count'] += 1
    speech['dialogue'] = dict(id=f'sql:{room["eventId"]}:{lot["roundId"]}:line:{speech["count"]}',
        kind=kind, line_index=index, text=line['text'], speaker=item.get('speaker', 'Gruk'),
        starts_at=milliseconds(now), ends_at=milliseconds(ends), duration_ms=duration)
    next_at = now + timedelta(milliseconds=max(5000, duration + 1000))
    cursor.execute('UPDATE auction_round SET dialogueState=?,dialogueNextAt=? WHERE roundId=?',
                   encode(speech), next_at, lot['roundId'])
    return True


def result(cursor, room, lot, outcome, online):
    """Freeze the cosmetic result before the immutable award is inserted."""
    state = room_state(room)
    item, rules = outcome['item'], json.loads(lot['settingsSnapshot'])
    outcome['bidder_ids'] = sorted({f'customer:{customer}' if customer else f'npc:{npc}'
        for customer, npc in cursor.execute('SELECT DISTINCT customerId,npcId FROM auction_bid WHERE roundId=?', lot['roundId'])})
    people = {}
    if rules['crowd_throws'] and outcome['winner_id']:
        for customer, admin, active, eligible, seat in cursor.execute('''SELECT p.customerId,c.isAdmin,c.isActive,p.isEligible,p.seat
            FROM auction_participant p JOIN customer c ON c.customerId=p.customerId WHERE p.eventId=?''', room['eventId']):
            people[f'customer:{customer}'] = dict(kind='admin' if admin else 'customer',
                eligible=bool(active and eligible), seat=seat if seat is not None else -1)
        for npc, eligible, seat in cursor.execute('SELECT npcId,isEligible,seat FROM auction_npc_participant WHERE eventId=?', room['eventId']):
            if npc >= 8 and npc not in state.get('class_crowd', {}).get('joined', []):
                continue
            people[f'npc:{npc}'] = dict(kind='npc', eligible=bool(eligible), seat=seat)
    present = {f'customer:{customer}' for customer in online}
    outcome['crowd_throws'] = plan_throws(people, present, outcome['bidder_ids'], outcome['winner_id'],
                                         rules['crowd_throws'], outcome['cue_id'])
    state['current'] = [dict(deepcopy(entry['residue']),
        visible_at=outcome['settled_at'] + 550 + entry['delay_ms'] + entry['flight_ms'] + 300)
        for entry in outcome['crowd_throws']]
    if outcome['outcome'] == 'sold' and item['slug'] == 'seven-wish-orbs':
        state['juice'] = dict(level=0, available=True)
    save_room(cursor, room, state)
    if outcome['outcome'] == 'sold' and item['slug'] == 'astral-prism':
        # Resolve once under the room's settlement lock. Only this run's latest
        # book sale counts; old Loot and admin gifts cannot cast this spell.
        book = cursor.execute('''SELECT TOP (1) r.resultSnapshot FROM auction_round r
            JOIN auction_item i ON i.itemId=r.itemId
            WHERE r.eventId=? AND r.generation=? AND i.slug='necronomicon'
              AND r.outcome IS NOT NULL AND r.roundId<? ORDER BY r.roundId DESC''',
            room['eventId'], room['generation'], lot['roundId']).fetchone()
        previous = json.loads(book[0]) if book and book[0] else {}
        owner = previous.get('winner_id') if previous.get('outcome') == 'sold' else None
        if owner and owner.startswith('customer:') and owner not in present:
            owner = None
        # Thrak is the permanent NPC with schema-fixed ID 2. Eligibility only
        # controls bidding; he remains in the audience even when unable to bid.
        outcome['spell'] = dict(origin_id=owner or 'npc:2', caster_name=previous.get('winner_name') if owner else 'Thrak', speaker='Necronomicon',
                                break_at=outcome['post_sale_at'] + 200,
                                unmake_at=outcome['post_sale_at'] + 1600)
        outcome['collapse_at'] = outcome['post_sale_at'] + 3200
        # The server owns the cinematic deadline; clients never extend settlement.
        outcome['finale_ends_at'] = outcome['collapse_at'] + 15000
        return 21.2
    if outcome['outcome'] == 'unsold':
        outcome['post_sale_at'] = None
        if item.get('unsold_comment'):
            outcome['unsold_comment_at'] = outcome['settled_at'] + 3000
            outcome['unsold_comment_ms'] = unsold_reading_ms(item['unsold_comment'])
        return 3 + ceil(outcome.get('unsold_comment_ms', 0) / 1000)
    closing = next((line['text'] for line in item.get('lines', []) if line['cue'] == 'sold'), 'Sold. Good purchase. No refunds.')
    reading = ceil(reading_ms(closing) / 1000) + (1 if item['slug'] in ('ronni-the-witch', 'necronomicon') else 2)
    return 3 + max(rules['celebration_seconds'],
                   {'seven-wish-orbs': 15, 'wabbajack': 8, 'unobtainium': 7.5}.get(item['slug'], reading))
