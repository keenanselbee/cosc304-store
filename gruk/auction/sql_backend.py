"""basic sql helpers; live auction functions still need finishing"""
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
    # TODO: return the shared room, current lot and private balance
    pass


def update_presence(actor, data, session_id):
    # TODO: save tab presence and assign a seat
    pass


def perform_action(actor, data):
    # TODO: check the action and save one receipt per request
    pass


def place_bid(actor, data):
    if data.get('action') != 'bid':
        raise AuctionError('invalid_input', 'Send a bid action.', 422)
    return perform_action(actor, data)


def accept_bid(cursor, room, user, data, now):
    # TODO: check the bid, balance and deadline before saving
    pass


def admin_action(cursor, room, action, data):
    # TODO: apply the host controls at a safe point
    pass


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
    # TODO: save the winner and charge once in the transaction
    pass


def settle_round(round_id, operation_id):
    request_identity(operation_id)
    integer(round_id, 1, 2147483647, 'Round')
    with transaction(True) as (cursor, room, now):
        lot = one(cursor, 'SELECT * FROM auction_round WHERE eventId=? AND roundId=?', room['eventId'], round_id)
        if not lot:
            raise AuctionError('stale_round', 'That round does not exist.')
        return save_result(cursor, room, lot, now)


def advance(cursor, room, now):
    # TODO: move to the next phase using the saved deadlines
    pass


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
