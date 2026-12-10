"""Account-owned entry and one-time event allowances. No bidding/settlement yet."""
import secrets
import re
import json
from flask import abort, current_app, g
from gruk.database.auction_catalogue import STATIC
from gruk.database.connection import get_connection, close_connection
from gruk.security.auth import current_user
from gruk.auction import class_bonus

ALLOCATIONS = {'dozens': (40, 60), 'hundreds': (200, 400), 'lost-count': (400, 1000)}
HOST_STARTING_EARS = 56723


def showcase_items(*, include_manual=False):
    """Enabled previews, plus manual Prism/BFG templates for live SQL rooms."""
    connection = get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        # Keep the existing showcase usable before an explicitly approved schema
        # upgrade. The live SQL launcher separately requires the current version.
        extended = cursor.execute("SELECT COL_LENGTH('auction_item','deedContent')").fetchone()[0] is not None
        content = 'i.deedContent,i.npcInterest,i.unsoldComment' if extended else "NULL,'low',NULL"
        rows = cursor.execute(f'''SELECT i.itemId,i.slug,i.itemName,
            i.kind,i.description,i.imagePath,i.effectKey,i.displayHeight,i.introduction,i.salesPitch,
            i.presentation,i.speakerName,{content},q.position
            FROM auction_event e
            JOIN auction_event_item q ON q.eventId=e.eventId
            JOIN auction_item i ON i.itemId=q.itemId
            WHERE e.isOpen=1 AND ((q.isEnabled=1 AND i.slug<>'big-friendly-greeting-device')
                OR (i.slug IN ('astral-prism','big-friendly-greeting-device') AND ?=1))
            ORDER BY q.position''', include_manual).fetchall()
        items = []
        for row in rows:
            item = dict(zip(('id','slug','name','kind','description','image','effect','height',
                             'introduction','sales_pitch','presentation','speaker',
                             'deed_content','npc_interest','unsold_comment','position'), row))
            deed = item.pop('deed_content')
            if deed:
                item['deed'] = json.loads(deed)
            # Metadata never selects arbitrary scripts, markup or remote assets.
            if (not re.fullmatch(r'images/auction/items/[a-z0-9-]+\.(png|webp)', item['image'])
                    or not (STATIC / item['image']).is_file()):
                item['image'] = None
            item['effect'] = item['effect'] if item['effect'] in ('none', 'lightning') else 'none'
            item['presentation'] = 'seated' if item['presentation'] == 'seated' else 'floating'
            item['lines'] = []
            items.append(item)
        by_id = {item['id']: item for item in items}
        for item_id, cue, line in cursor.execute('''SELECT l.itemId,l.cue,l.lineText
                FROM auction_item_line l JOIN auction_event_item q ON q.itemId=l.itemId
                JOIN auction_event e ON e.eventId=q.eventId
                JOIN auction_item i ON i.itemId=l.itemId
                WHERE e.isOpen=1 AND ((q.isEnabled=1 AND i.slug<>'big-friendly-greeting-device')
                    OR (i.slug IN ('astral-prism','big-friendly-greeting-device') AND ?=1))
                ORDER BY l.itemId,l.lineNumber''', include_manual):
            by_id[item_id]['lines'].append({'cue': cue, 'text': line})
        return items
    finally:
        close_connection(connection, cursor)


def participant():
    if hasattr(g, 'auction_participant'):
        return g.auction_participant
    g.auction_participant = None
    user = current_user()
    if not user:
        return None
    connection = get_connection()
    cursor = None
    try:
        row = connection.cursor().execute('''SELECT p.eventId,p.elfCount,p.startingEars,p.balance,p.classDemoBonus
            FROM auction_participant p JOIN auction_event e ON e.eventId=p.eventId
            WHERE p.customerId=? AND e.isOpen=1''', user['id']).fetchone()
        if row:
            g.auction_participant = {'id': f'{row[0]}-{user["id"]}', 'name': user['username'],
                'elf_count': row[1], 'starting_ears': row[2] + row[4], 'balance': row[3],
                'class_demo_bonus': row[4]}
        return g.auction_participant
    except Exception:
        current_app.logger.exception('Unable to load auction participation')
        abort(503, description='Auction access is temporarily unavailable.')
    finally:
        close_connection(connection, cursor)


def join_event(count):
    user = current_user()
    if not user or count not in ALLOCATIONS:
        abort(403)
    connection = get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute('SET XACT_ABORT ON')
        event = cursor.execute('SELECT eventId FROM auction_event WITH (HOLDLOCK) WHERE isOpen=1').fetchone()
        if not event:
            abort(409, description='No auction event is open.')
        # Read room mode before locking/inserting this customer's participation.
        # Scheduler writers lock room then participation; never invert that order.
        bonus_available = not user['is_admin'] and class_bonus.available(cursor, event[0])
        # One lock per customer/event serializes concurrent submissions without
        # blocking everyone else. The primary key is a second uniqueness boundary.
        cursor.execute('''DECLARE @result int;
            EXEC @result=sys.sp_getapplock @Resource=?, @LockMode='Exclusive',
                @LockOwner='Transaction', @LockTimeout=5000;
            IF @result<0 THROW 51000, 'Auction entry busy', 1;''', f'auction-entry:{event[0]}:{user["id"]}')
        if not cursor.execute('SELECT customerId FROM auction_participant WHERE eventId=? AND customerId=?',
                              event[0], user['id']).fetchone():
            low, high = ALLOCATIONS[count]
            amount = HOST_STARTING_EARS if user['is_admin'] else low + secrets.randbelow(high - low + 1)
            cursor.execute('''INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance)
                VALUES (?,?,?,?,?)''', event[0], user['id'], count, amount, amount)
        if bonus_available:
            class_bonus.grant(cursor, event[0], customer=user['id'])
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        close_connection(connection, cursor)
    g.pop('auction_participant', None)
    return participant()
