"""a shared sql auction with human bids and saved winnings"""
from contextlib import contextmanager
from datetime import timedelta, timezone
import json
import re

from gruk.auction.contracts import AuctionError, DEFAULT_SETTINGS, integer, request_identity, validate_settings
from gruk.database.connection import get_connection

deed_namespace = 'sql'
BASIC_SETTINGS = dict(DEFAULT_SETTINGS, difficulty='off', crowd_scaling=False,
                      npc_round_funding=False, crowd_throws=False, patron_enabled=False)
EDITABLE_SETTINGS = {'opening', 'increment', 'bid_seconds', 'bid_extension_seconds', 'bid_max_seconds',
                     'gathering_seconds', 'intro_seconds', 'result_seconds', 'celebration_seconds', 'auto_start'}


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


def milliseconds(value):
    return int(value.replace(tzinfo=timezone.utc).timestamp() * 1000) if value else None


def one(cursor, sql, *parameters):
    cursor.execute(sql, *parameters)
    row = cursor.fetchone()
    return dict(zip((column[0] for column in cursor.description), row)) if row else None


@contextmanager
def transaction(write=False):
    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute('SET XACT_ABORT ON; SET LOCK_TIMEOUT 5000;')
        # every writer takes the room lock first
        hint = 'XLOCK,HOLDLOCK' if write else 'HOLDLOCK'
        room = one(cursor, f'''SELECT r.* FROM auction_room r WITH ({hint})
            JOIN auction_event e ON e.eventId=r.eventId WHERE e.isOpen=1''')
        if not room:
            raise AuctionError('unavailable', 'The auction room has not been set up.', 503)
        room['rules'] = json.loads(room['settings']) if room['settings'] else BASIC_SETTINGS.copy()
        now = cursor.execute('SELECT SYSUTCDATETIME()').fetchone()[0]
        yield cursor, room, now
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def person(cursor, room, actor, require_join=True):
    match = re.fullmatch(r'customer:([1-9][0-9]{0,9})', str(actor.get('id', '')))
    if not match:
        raise AuctionError('unauthenticated', 'Sign in again.', 401)
    user = one(cursor, '''SELECT c.customerId,c.userid,c.isAdmin,p.balance,p.seat,p.isEligible
        FROM customer c LEFT JOIN auction_participant p ON p.customerId=c.customerId AND p.eventId=?
        WHERE c.customerId=? AND c.isActive=1''', room['eventId'], int(match[1]))
    if not user:
        raise AuctionError('unauthenticated', 'Sign in again.', 401)
    if require_join and user['balance'] is None and not user['isAdmin']:
        raise AuctionError('not_joined', 'Speak to Gruk before entering the auction.', 403)
    return user


def current_round(cursor, room):
    return one(cursor, 'SELECT * FROM auction_round WHERE eventId=? AND isCurrent=1', room['eventId'])


def changed(cursor, room):
    cursor.execute('UPDATE auction_room SET revision=revision+1 WHERE eventId=?', room['eventId'])


def present(cursor, event_id, now):
    return {row[0] for row in cursor.execute('''SELECT DISTINCT p.customerId FROM auction_presence p
        JOIN customer c ON c.customerId=p.customerId WHERE p.eventId=? AND p.expiresAt>? AND c.isActive=1''',
                                           event_id, now)}


def get_room_state(actor):
    with transaction() as (cursor, room, now):
        user = person(cursor, room, actor)
        lot = current_round(cursor, room)
        online = present(cursor, room['eventId'], now)
        roster = []
        for customer_id, name, admin, seat, eligible in cursor.execute('''SELECT c.customerId,c.userid,
                c.isAdmin,p.seat,p.isEligible FROM auction_participant p
                JOIN customer c ON c.customerId=p.customerId WHERE p.eventId=? AND p.seat IS NOT NULL
                ORDER BY p.seat''', room['eventId']):
            roster.append(dict(id=f'customer:{customer_id}', name=name, kind='admin' if admin else 'customer',
                               seat=seat, eligible=bool(eligible), present=customer_id in online,
                               leading=bool(lot and lot['leaderId'] == customer_id)))
        round_state, bids, result = None, [], None
        if lot:
            result = json.loads(lot['resultSnapshot']) if lot['resultSnapshot'] else None
            rules = json.loads(lot['settingsSnapshot'])
            leader = dict(id=f'customer:{lot["leaderId"]}', name=lot['leaderName']) if lot['leaderId'] else None
            round_state = dict(id=lot['roundId'], item=json.loads(lot['itemSnapshot']), settings=rules,
                               opening=rules['opening'], increment=rules['increment'], amount=lot['offer'],
                               leader=leader, result=result, intro_started_at=milliseconds(lot['introStartedAt']),
                               bid_started_at=milliseconds(lot['bidStartedAt']), bid_deadline=milliseconds(lot['bidDeadline']),
                               hard_deadline=milliseconds(lot['hardDeadline']), dialogue=None)
            for bid_id, customer_id, amount, accepted in cursor.execute('''SELECT TOP (10) bidId,customerId,
                    amount,acceptedAt FROM auction_bid WHERE roundId=? ORDER BY bidId DESC''', lot['roundId']):
                bids.append(dict(id=bid_id, actor_id=f'customer:{customer_id}', round_id=lot['roundId'],
                                 amount=amount, time=milliseconds(accepted)))
            bids.reverse()
        return dict(simulation=False, server_time=milliseconds(now), generation=room['generation'],
                    revision=room['revision'], phase=room['phase'], deadline=milliseconds(room['deadline']),
                    empty_deadline=None, paused=bool(room['paused']), settings=room['rules'],
                    settings_revision=room['settingsRevision'], round=round_state, result=result, bids=bids,
                    roster=roster, appearance_seed=f'sql-{room["eventId"]}', stage_clutter=[], patron=None,
                    juice=dict(level=0, available=False), me=dict(id=actor['id'], name=user['userid'],
                    balance=user['balance'] or 0, eligible=bool(user['isEligible']), is_admin=bool(user['isAdmin'])))


def update_presence(actor, data, session_id):
    tab = request_identity(data.get('tab_id'))
    if type(data.get('visible')) is not bool or not re.fullmatch(r'[0-9a-f]{64}', session_id):
        raise AuctionError('invalid_input', 'Send a valid tab presence.', 422)
    with transaction(True) as (cursor, room, now):
        user = person(cursor, room, actor)
        if user['balance'] is None:
            raise AuctionError('not_joined', 'Speak to Gruk before entering the auction.', 403)
        if type(data.get('generation')) is not int or data['generation'] != room['generation']:
            raise AuctionError('stale_generation', 'The room restarted. Refresh its state.')
        event, customer = room['eventId'], user['customerId']
        cursor.execute('DELETE FROM auction_presence WHERE eventId=? AND expiresAt<=?', event, now)
        cursor.execute('''DELETE FROM auction_presence
            WHERE eventId=? AND customerId=? AND sessionHash=? AND tabId=?''', event, customer, session_id, tab)
        if data['visible']:
            if user['seat'] is None:
                seat = -1 if user['isAdmin'] else cursor.execute('''SELECT COALESCE(MAX(seat)+1,7)
                    FROM auction_participant WHERE eventId=? AND seat>=7''', event).fetchone()[0]
                if seat > 206:
                    raise AuctionError('room_full', 'All customer seats are assigned.')
                cursor.execute('UPDATE auction_participant SET seat=? WHERE eventId=? AND customerId=?', seat, event, customer)
            count = cursor.execute('SELECT COUNT(*) FROM auction_presence WHERE eventId=? AND customerId=?', event, customer).fetchone()[0]
            if count >= 4:
                raise AuctionError('too_many_tabs', 'Use at most four active auction tabs.')
            cursor.execute('''INSERT INTO auction_presence(eventId,customerId,sessionHash,tabId,expiresAt)
                VALUES (?,?,?,?,?)''', event, customer, session_id, tab, now + timedelta(seconds=15))
        changed(cursor, room)
    return dict(state=get_room_state(actor))


def perform_action(actor, data):
    request_id = request_identity(data.get('request_id'))
    payload = encode(data)
    with transaction(True) as (cursor, room, now):
        user = person(cursor, room, actor)
        action = data.get('action')
        if action != 'bid' and not user['isAdmin']:
            raise AuctionError('forbidden', 'Administrator access is required.', 403)
        saved = one(cursor, '''SELECT payload,response FROM auction_request_receipt
            WHERE eventId=? AND customerId=? AND requestId=?''', room['eventId'], user['customerId'], request_id)
        if saved:
            if saved['payload'] != payload:
                raise AuctionError('request_conflict', 'This request ID was already used for another action.')
            receipt = json.loads(saved['response'])
        else:
            if type(data.get('generation')) is not int or data['generation'] != room['generation']:
                raise AuctionError('stale_generation', 'The room restarted. Refresh its state.')
            receipt = dict(request_id=request_id, status='applied')
            if action == 'bid':
                receipt.update(status='accepted', bid_id=accept_bid(cursor, room, user, data, now))
            else:
                admin_action(cursor, room, action, data)
            cursor.execute('''INSERT INTO auction_request_receipt(eventId,customerId,requestId,payload,response)
                VALUES (?,?,?,?,?)''', room['eventId'], user['customerId'], request_id, payload, encode(receipt))
            changed(cursor, room)
    return dict(receipt, state=get_room_state(actor))


def place_bid(actor, data):
    if data.get('action') != 'bid':
        raise AuctionError('invalid_input', 'Send a bid action.', 422)
    return perform_action(actor, data)


def accept_bid(cursor, room, user, data, now):
    lot = current_round(cursor, room)
    if not lot or type(data.get('round_id')) is not int or data['round_id'] != lot['roundId']:
        raise AuctionError('stale_round', 'That item is no longer accepting bids.')
    if room['phase'] != 'bidding' or now >= lot['bidDeadline']:
        raise AuctionError('round_closed', 'Bidding has closed for this item.')
    if not user['isEligible']:
        raise AuctionError('restricted', 'Bidding is unavailable for your account.', 403)
    if user['customerId'] not in present(cursor, room['eventId'], now):
        raise AuctionError('not_present', 'Reconnect to the auction before bidding.')
    if user['customerId'] == lot['leaderId']:
        raise AuctionError('already_leading', 'You are already leading.')
    amount = integer(data.get('amount'), 5, 1000000, 'Bid')
    rules = json.loads(lot['settingsSnapshot'])
    minimum = lot['offer'] + rules['increment'] if lot['leaderId'] else rules['opening']
    if amount < minimum:
        raise AuctionError('too_low', f'The next bid is at least {minimum} ears.')
    if amount > user['balance']:
        raise AuctionError('insufficient_funds', 'You do not have enough ears for that bid.')
    deadline = min(lot['hardDeadline'], max(lot['bidDeadline'], now + timedelta(seconds=rules['bid_extension_seconds'])))
    bid_id = cursor.execute('''INSERT INTO auction_bid(eventId,roundId,customerId,amount,requestId,acceptedAt)
        OUTPUT INSERTED.bidId VALUES (?,?,?,?,?,?)''', room['eventId'], lot['roundId'], user['customerId'],
                            amount, data['request_id'], now).fetchone()[0]
    cursor.execute('''UPDATE auction_round SET leaderId=?,leaderName=?,offer=?,bidDeadline=? WHERE roundId=?''',
                   user['customerId'], user['userid'], amount, deadline, lot['roundId'])
    cursor.execute('UPDATE auction_room SET deadline=? WHERE eventId=?', deadline, room['eventId'])
    return bid_id


def admin_action(cursor, room, action, data):
    event = room['eventId']
    if action in ('pause', 'resume'):
        cursor.execute('UPDATE auction_room SET paused=? WHERE eventId=?', action == 'pause', event)
        if action == 'resume' and room['phase'] == 'waiting':
            cursor.execute('''UPDATE auction_room SET phase='gathering',
                deadline=DATEADD(second,?,SYSUTCDATETIME()) WHERE eventId=?''', room['rules']['gathering_seconds'], event)
    elif action == 'settings':
        changes = data.get('settings')
        if not isinstance(changes, dict) or set(changes) - EDITABLE_SETTINGS:
            raise AuctionError('invalid_settings', 'Choose basic bidding and timing settings.', 422)
        if type(data.get('settings_revision')) is not int or data['settings_revision'] != room['settingsRevision']:
            raise AuctionError('stale_settings', 'Settings changed. Reload before editing.')
        rules = validate_settings(room['rules'], changes)
        cursor.execute('UPDATE auction_room SET settings=?,settingsRevision=settingsRevision+1 WHERE eventId=?', encode(rules), event)
    elif action in ('reset_room', 'select_item'):
        if room['phase'] != 'waiting' or not room['paused']:
            raise AuctionError('round_busy', 'Pause and wait for the current result to finish first.')
        if action == 'select_item':
            if not isinstance(data.get('slug'), str) or len(data['slug']) > 64:
                raise AuctionError('invalid_item', 'Choose an enabled auction item.', 422)
            item = one(cursor, '''SELECT q.position FROM auction_event_item q JOIN auction_item i ON i.itemId=q.itemId
                WHERE q.eventId=? AND q.isEnabled=1 AND i.slug=?''', event, data['slug'])
            if not item:
                raise AuctionError('invalid_item', 'Choose an enabled auction item.', 422)
            cursor.execute('UPDATE auction_room SET lineupPosition=? WHERE eventId=?', item['position'], event)
        else:
            cursor.execute('UPDATE auction_room SET generation=generation+1,lineupPosition=1 WHERE eventId=?', event)
    else:
        raise AuctionError('unsupported_action', 'That control is not part of the basic SQL auction.', 422)


def new_round(cursor, room, now):
    item = one(cursor, '''SELECT TOP (1) i.itemId AS id,i.slug,i.itemName AS name,i.kind,i.description,
        i.imagePath AS image,i.effectKey AS effect,i.displayHeight AS height,i.introduction,
        i.salesPitch AS sales_pitch,i.presentation,i.speakerName AS speaker,q.position
        FROM auction_event_item q JOIN auction_item i ON i.itemId=q.itemId
        WHERE q.eventId=? AND q.isEnabled=1
        ORDER BY CASE WHEN q.position>=? THEN 0 ELSE 1 END,q.position''', room['eventId'], room['lineupPosition'])
    if not item:
        cursor.execute("UPDATE auction_room SET phase='waiting',deadline=NULL WHERE eventId=?", room['eventId'])
        return
    item['lines'] = [dict(cue=row[0], text=row[1]) for row in cursor.execute(
        'SELECT cue,lineText FROM auction_item_line WHERE itemId=? ORDER BY lineNumber', item['id'])]
    cursor.execute('''INSERT INTO auction_round(eventId,generation,itemId,itemSnapshot,settingsSnapshot,introStartedAt)
        VALUES (?,?,?,?,?,?)''', room['eventId'], room['generation'], item['id'], encode(item), encode(room['rules']), now)
    cursor.execute('''UPDATE auction_room SET phase='introduction',deadline=?,lineupPosition=? WHERE eventId=?''',
                   now + timedelta(seconds=room['rules']['intro_seconds']), item['position'], room['eventId'])


def save_result(cursor, room, lot, now):
    if lot['outcome']:
        return json.loads(lot['resultSnapshot'])
    if room['phase'] != 'bidding' or not lot['isCurrent'] or now < lot['bidDeadline']:
        raise AuctionError('round_open', 'The bidding window has not closed.')
    item, rules = json.loads(lot['itemSnapshot']), json.loads(lot['settingsSnapshot'])
    outcome = 'unsold' if lot['leaderId'] is None else 'vanished' if item['slug'] == 'unobtainium' else 'sold'
    charge = lot['offer'] if outcome == 'sold' else 0
    if charge:
        cursor.execute('''UPDATE auction_participant SET balance=balance-?
            WHERE eventId=? AND customerId=? AND balance>=?''', charge, room['eventId'], lot['leaderId'], charge)
        if cursor.rowcount != 1:
            raise AuctionError('settlement_failed', 'The winning balance needs review. The round is held.', 503)
    result = dict(round_id=lot['roundId'], item=item, outcome=outcome, offer=lot['offer'], charge=charge,
                  winner_id=f'customer:{lot["leaderId"]}' if lot['leaderId'] else None,
                  winner_name=lot['leaderName'], settled_at=milliseconds(now), post_sale_at=milliseconds(now) + 3000,
                  cue_id=f'sql:{room["eventId"]}:{lot["roundId"]}', crowd_throws=[])
    duration = 3 + max(rules['celebration_seconds'], {'seven-wish-orbs': 15, 'wabbajack': 8, 'unobtainium': 6}.get(item['slug'], 6))
    cursor.execute('''UPDATE auction_round SET outcome=?,charge=?,settledAt=?,resultSnapshot=? WHERE roundId=?''',
                   outcome, charge, now, encode(result), lot['roundId'])
    cursor.execute("UPDATE auction_room SET phase='celebration',deadline=? WHERE eventId=?",
                   now + timedelta(seconds=duration), room['eventId'])
    changed(cursor, room)
    return result


def settle_round(round_id, operation_id):
    request_identity(operation_id)
    integer(round_id, 1, 2147483647, 'Round')
    with transaction(True) as (cursor, room, now):
        lot = one(cursor, 'SELECT * FROM auction_round WHERE eventId=? AND roundId=?', room['eventId'], round_id)
        if not lot:
            raise AuctionError('stale_round', 'That round does not exist.')
        return save_result(cursor, room, lot, now)


def advance(cursor, room, now):
    phase = room['phase']
    online = present(cursor, room['eventId'], now)
    if phase == 'waiting':
        if not online or room['paused'] or not room['rules']['auto_start']:
            return
        cursor.execute("UPDATE auction_room SET phase='gathering',deadline=? WHERE eventId=?",
                       now + timedelta(seconds=room['rules']['gathering_seconds']), room['eventId'])
    elif not room['deadline'] or now < room['deadline']:
        return
    elif phase == 'gathering':
        if not online or room['paused']:
            cursor.execute("UPDATE auction_room SET phase='waiting',deadline=NULL WHERE eventId=?", room['eventId'])
        else:
            new_round(cursor, room, now)
    else:
        lot = current_round(cursor, room)
        if not lot:
            raise AuctionError('unavailable', 'The current round needs review.', 503)
        rules = json.loads(lot['settingsSnapshot'])
        if phase == 'introduction':
            deadline = now + timedelta(seconds=rules['bid_seconds'])
            cursor.execute('UPDATE auction_round SET bidStartedAt=?,bidDeadline=?,hardDeadline=? WHERE roundId=?',
                           now, deadline, now + timedelta(seconds=rules['bid_max_seconds']), lot['roundId'])
            cursor.execute("UPDATE auction_room SET phase='bidding',deadline=? WHERE eventId=?", deadline, room['eventId'])
        elif phase == 'bidding':
            save_result(cursor, room, lot, now)
            return
        elif phase == 'celebration':
            cursor.execute("UPDATE auction_room SET phase='results',deadline=? WHERE eventId=?",
                           now + timedelta(seconds=rules['result_seconds']), room['eventId'])
        elif phase == 'results':
            cursor.execute('UPDATE auction_round SET isCurrent=0 WHERE roundId=?', lot['roundId'])
            cursor.execute('''UPDATE auction_room SET phase='waiting',deadline=NULL,
                lineupPosition=lineupPosition+1 WHERE eventId=?''', room['eventId'])
    changed(cursor, room)


def tick():
    with transaction(True) as (cursor, room, now):
        advance(cursor, room, now)


def get_winnings(actor):
    with transaction() as (cursor, room, now):
        user = person(cursor, room, actor, require_join=False)
        return [json.loads(row[0]) for row in cursor.execute('''SELECT TOP (100) resultSnapshot
            FROM auction_round WHERE leaderId=? AND outcome IN ('sold','vanished') ORDER BY roundId DESC''', user['customerId'])]


def owned_image(actor, round_id):
    with transaction() as (cursor, room, now):
        user = person(cursor, room, actor, require_join=False)
        row = cursor.execute('''SELECT itemSnapshot FROM auction_round
            WHERE roundId=? AND leaderId=? AND outcome='sold' ''', round_id, user['customerId']).fetchone()
        if not row:
            raise AuctionError('not_owned', 'You do not own that collectible.', 404)
        return json.loads(row[0])


def owned_deed(actor, round_id):
    raise AuctionError('unavailable', 'Deeds are not included in the basic SQL auction.', 404)


def adjust_auction_balances(actor, data):
    raise AuctionError('unsupported_action', 'Balance gifts are not included in the basic SQL auction.', 422)
