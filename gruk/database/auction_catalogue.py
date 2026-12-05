"""Explicit, transactional catalogue import; never run on ordinary page requests."""
import argparse
import json
from pathlib import Path
import re

from gruk.auction.deeds import validate_content
from gruk.auction.npc_policy import INTEREST
from gruk.database.connection import get_connection, close_connection

CATALOGUE = Path(__file__).with_name('auction-catalogue.json')
STATIC = Path(__file__).resolve().parents[2] / 'static'
FIELDS = ('slug', 'name', 'kind', 'description', 'image', 'effect',
          'display_height', 'introduction', 'sales_pitch')
PRESENTATION_FIELDS = {'presentation', 'speaker', 'lines', 'deed', 'npc_interest', 'unsold_comment', 'enabled'}


def load_catalogue(path=CATALOGUE):
    items = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(items, list) or not 1 <= len(items) <= 100:
        raise ValueError('Catalogue must contain 1-100 items')
    slugs = set()
    for item in items:
        if not isinstance(item, dict) or not set(FIELDS) <= set(item) or set(item) - set(FIELDS) - PRESENTATION_FIELDS:
            raise ValueError('Each item must contain the documented catalogue fields')
        item.setdefault('presentation', 'floating')
        item.setdefault('speaker', '')
        item.setdefault('lines', [])
        item.setdefault('npc_interest', 'low')
        if type(item.get('enabled', True)) is not bool:
            raise ValueError('Enabled must be a boolean')
        if 'unsold_comment' in item and (not isinstance(item['unsold_comment'], str)
                or not 1 <= len(item['unsold_comment']) <= 240
                or any(ord(char) < 32 for char in item['unsold_comment'])):
            raise ValueError('Invalid Gruk unsold comment')
        if not isinstance(item['npc_interest'], str) or item['npc_interest'] not in INTEREST:
            raise ValueError('Unsupported NPC item interest')
        if 'deed' in item:
            validate_content(item['deed'])
        if item['presentation'] not in ('floating', 'seated'):
            raise ValueError('Unsupported item presentation')
        if not isinstance(item['speaker'], str) or len(item['speaker']) > 80:
            raise ValueError('Invalid item speaker')
        if not isinstance(item['lines'], list) or len(item['lines']) > 20:
            raise ValueError('Use at most twenty item lines')
        for line in item['lines']:
            if (not isinstance(line, dict) or set(line) != {'cue', 'text'}
                    or line['cue'] not in ('reply', 'idle', 'bid', 'sold')
                    or not isinstance(line['text'], str) or not 1 <= len(line['text']) <= 240):
                raise ValueError('Invalid item dialogue line')
        if item['lines'] and not item['speaker'].strip():
            raise ValueError('Dialogue needs a speaker')
        for key, maximum in [('slug', 64), ('name', 120), ('description', 600),
                             ('image', 180), ('introduction', 240), ('sales_pitch', 240)]:
            if not isinstance(item[key], str) or not 1 <= len(item[key]) <= maximum:
                raise ValueError(f'Invalid item {key}')
        if not re.fullmatch(r'[a-z][a-z0-9-]{0,63}', item['slug']) or item['slug'] in slugs:
            raise ValueError('Use unique lowercase item slugs')
        slugs.add(item['slug'])
        if item['kind'] not in ('Weapon', 'Grimoire', 'Reagent', 'Relic'):
            raise ValueError('Unsupported item kind')
        if item['effect'] not in ('none', 'lightning'):
            raise ValueError('Unsupported presentation effect')
        if type(item['display_height']) is not int or not 100 <= item['display_height'] <= 260:
            raise ValueError('Item display_height must be 100-260 room pixels')
        # Catalogue assets are local raster files. Never accept URLs or traversal.
        if not re.fullmatch(r'images/auction/items/[a-z0-9-]+\.(png|webp)', item['image']):
            raise ValueError('Use an image in static/images/auction/items')
        if not (STATIC / item['image']).is_file():
            raise ValueError(f'Missing item artwork: {item["image"]}')
    return items


def import_catalogue(cursor, items, event_id):
    """Caller owns commit/rollback; preserve lineup choices and saved round content."""
    # Developer-only import: conflicting concurrent imports fail the unique
    # constraints and roll back. No background job or custom lock is needed.
    if not cursor.execute('SELECT eventId FROM auction_event WHERE eventId=?', event_id).fetchone():
        raise ValueError('Auction event does not exist')
    # Migration 8 also invokes this importer before the later columns exist.
    extended = cursor.execute("SELECT COL_LENGTH('auction_item','deedContent')").fetchone()[0] is not None
    for item in items:
        row = cursor.execute('SELECT itemId FROM auction_item WHERE slug=?', item['slug']).fetchone()
        values = [item[key] for key in FIELDS[1:]]
        if row:
            item_id = row[0]
            cursor.execute('''UPDATE auction_item SET itemName=?,kind=?,description=?,imagePath=?,
                effectKey=?,displayHeight=?,introduction=?,salesPitch=? WHERE itemId=?''', *values, item_id)
        else:
            item_id = cursor.execute('''INSERT INTO auction_item
                (itemName,kind,description,imagePath,effectKey,displayHeight,introduction,salesPitch,slug)
                OUTPUT INSERTED.itemId VALUES (?,?,?,?,?,?,?,?,?)''', *values, item['slug']).fetchone()[0]
        cursor.execute('UPDATE auction_item SET presentation=?,speakerName=? WHERE itemId=?',
                       item.get('presentation', 'floating'), item.get('speaker', ''), item_id)
        if extended:
            deed = item.get('deed')
            if deed is not None:
                validate_content(deed)
            interest, comment = item.get('npc_interest', 'low'), item.get('unsold_comment')
            if interest not in INTEREST or (comment is not None and
                    (not isinstance(comment, str) or not 1 <= len(comment) <= 240
                     or any(ord(char) < 32 for char in comment))):
                raise ValueError('Invalid auction policy or unsold comment')
            cursor.execute('UPDATE auction_item SET deedContent=?,npcInterest=?,unsoldComment=? WHERE itemId=?',
                           json.dumps(deed, ensure_ascii=False, sort_keys=True) if deed else None,
                           interest, comment, item_id)
        cursor.execute('DELETE FROM auction_item_line WHERE itemId=?', item_id)
        for number, line in enumerate(item.get('lines', []), 1):
            cursor.execute('INSERT INTO auction_item_line(itemId,lineNumber,cue,lineText) VALUES (?,?,?,?)',
                           item_id, number, line['cue'], line['text'])
        if not cursor.execute('SELECT itemId FROM auction_event_item WHERE eventId=? AND itemId=?',
                              event_id, item_id).fetchone():
            cursor.execute('''INSERT INTO auction_event_item(eventId,itemId,position,isEnabled)
                SELECT ?,?,COALESCE(MAX(position),0)+1,? FROM auction_event_item WHERE eventId=?''',
                           event_id, item_id, item.get('enabled', True), event_id)


def reorder_lineup(cursor, slugs, event_id):
    """Apply catalogue order only; caller owns the transaction. Keep IDs/flags."""
    rows = cursor.execute('''SELECT q.itemId,i.slug,q.position
        FROM auction_event_item q JOIN auction_item i ON i.itemId=q.itemId
        WHERE q.eventId=? ORDER BY q.position''', event_id).fetchall()
    by_slug = {row[1]: row[0] for row in rows}
    if not slugs or len(set(slugs)) != len(slugs) or any(slug not in by_slug for slug in slugs):
        raise ValueError('Reordering requires unique items already in this event lineup')
    ordered = [by_slug[slug] for slug in slugs]
    ordered += [row[0] for row in rows if row[1] not in slugs]
    # Move above the occupied range first, avoiding the unique event/position
    # constraint during swaps. Positive temporary positions remain transactional.
    offset = max(row[2] for row in rows)
    for position, item_id in enumerate(ordered, 1):
        cursor.execute('UPDATE auction_event_item SET position=? WHERE eventId=? AND itemId=?',
                       offset + position, event_id, item_id)
    for position, item_id in enumerate(ordered, 1):
        cursor.execute('UPDATE auction_event_item SET position=? WHERE eventId=? AND itemId=?',
                       position, event_id, item_id)


def apply_lineup(cursor, items, event_id):
    """Explicitly adopt file order and enabled flags; preserve item/award identities."""
    reorder_lineup(cursor, [item['slug'] for item in items], event_id)
    for item in items:
        cursor.execute('''UPDATE q SET isEnabled=? FROM auction_event_item q
            JOIN auction_item i ON i.itemId=q.itemId WHERE q.eventId=? AND i.slug=?''',
                       item.get('enabled', True), event_id, item['slug'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--file', type=Path, default=CATALOGUE)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument('--event', type=int)
    target.add_argument('--current-event', action='store_true', help='Import into the single open auction event')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--reorder-only', action='store_true',
                        help='Apply file order to existing lineup; do not change item content or enabled flags')
    mode.add_argument('--apply-lineup', action='store_true',
                      help='Import content and explicitly adopt file order and enabled flags')
    args = parser.parse_args()
    items = load_catalogue(args.file)
    connection = get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute('SET XACT_ABORT ON')
        if args.current_event:
            events = cursor.execute('SELECT eventId FROM auction_event WHERE isOpen=1').fetchall()
            if len(events) != 1:
                raise ValueError('Expected one open auction event')
            args.event = events[0][0]
        if args.reorder_only:
            reorder_lineup(cursor, [item['slug'] for item in items], args.event)
        else:
            import_catalogue(cursor, items, args.event)
            if args.apply_lineup:
                apply_lineup(cursor, items, args.event)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        close_connection(connection, cursor)
    if args.reorder_only:
        print(f'Reordered event {args.event}; item content, IDs and enabled flags preserved.')
    elif args.apply_lineup:
        print(f'Imported {len(items)} items; event {args.event} order and enabled flags applied.')
    else:
        print(f'Imported {len(items)} items; event {args.event} lineup preserved and extended.')


if __name__ == '__main__':
    main()
