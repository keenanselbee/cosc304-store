"""Explicit shop content import. Never reset records, reprice orders or add stock."""
import argparse
import json
from pathlib import Path
import re
from functools import lru_cache

SELLABLE_CATEGORIES = ('Weapons', 'Armour', 'Potions', 'Adventuring Gear', 'Magic & Curios')
ACTIVE_ADDITIONS = frozenset((13, 14, 15, 18, 22, 24, 25))
CATALOGUE = Path(__file__).with_name('shop-catalogue.json')
STATIC = Path(__file__).resolve().parents[2] / 'static'


def load_catalogue(path=CATALOGUE):
    items = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(items, list) or len(items) != 21:
        raise ValueError('Shop expansion requires the 21 existing products')
    ids = set()
    for item in items:
        if set(item) != {'id', 'name', 'category', 'description', 'pitch', 'image', 'gruk_image'}:
            raise ValueError('Unexpected shop content fields')
        number = item['id']
        if type(number) is not int or number not in range(9, 30) or number in ids:
            raise ValueError('Use unique existing product IDs 9-29')
        ids.add(number)
        active = number in ACTIVE_ADDITIONS
        if item['category'] not in (SELLABLE_CATEGORIES if active else ('Past Stock',)):
            raise ValueError('Only the seven approved additions may be activated')
        for field, maximum in (('name', 40), ('description', 1000), ('pitch', 240)):
            value = item[field]
            if not isinstance(value, str) or len(value) > maximum or (field != 'pitch' and not value.strip()):
                raise ValueError(f'Invalid shop {field}')
        if active and not item['pitch'].strip():
            raise ValueError('Active additions require a Gruk pitch')
        for field in ('image', 'gruk_image'):
            value = item[field]
            if field == 'gruk_image' and not active and value is None:
                continue
            if not isinstance(value, str) or not re.fullmatch(r'images/products/[a-z0-9-]+\.png', value):
                raise ValueError('Use local product PNG paths')
        if not active and item['gruk_image'] is not None:
            raise ValueError('Retired additions use standalone artwork only')
    return items


@lru_cache(maxsize=1)
def pitches():
    return {item['id']: item['pitch'] for item in load_catalogue() if item['pitch']}


def load_pictures(items):
    """Read/validate every file before starting SQL updates."""
    from PIL import Image
    from io import BytesIO
    pictures = {}
    for item in items:
        portrait = None
        for field in ('image', 'gruk_image'):
            if item[field] is None:
                continue
            data = (STATIC / item[field]).read_bytes()
            with Image.open(BytesIO(data)) as image:
                if image.format != 'PNG' or image.width > 4096 or image.height > 4096:
                    raise ValueError('Unsupported product image')
                image.verify()
            if field == 'gruk_image':
                portrait = data
        pictures[item['id']] = (item['image'], portrait)
    return pictures


def import_catalogue(cursor, items, pictures):
    """Caller commits/rolls back; validate identities under locks before any writes."""
    rows = cursor.execute('''SELECT productId, productName FROM product WITH (UPDLOCK, HOLDLOCK)
                             WHERE productId BETWEEN 9 AND 29 ORDER BY productId''').fetchall()
    if {row[0]: row[1] for row in rows} != {item['id']: item['name'] for item in items}:
        raise ValueError('Existing product IDs/names differ from the selected catalogue')
    categories = {}
    for name in (*SELLABLE_CATEGORIES, 'Past Stock'):
        rows = cursor.execute('SELECT categoryId FROM category WITH (UPDLOCK, HOLDLOCK) WHERE categoryName=?', name).fetchall()
        if len(rows) > 1:
            raise ValueError('Duplicate category names require review')
        categories[name] = rows[0][0] if rows else cursor.execute(
            'INSERT INTO category(categoryName) OUTPUT INSERTED.categoryId VALUES (?)', name).fetchone()[0]
    for item in items:
        url, portrait = pictures[item['id']]
        cursor.execute('''UPDATE product SET categoryId=?, productDesc=?, productImageURL=?, productImage=?
                          WHERE productId=? AND productName=?''',
                       categories[item['category']], item['description'], url, portrait, item['id'], item['name'])


def main():
    from gruk.database.connection import get_connection, close_connection
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Commit validated content; default rolls back the preview')
    args = parser.parse_args()
    items = load_catalogue()
    pictures = load_pictures(items)
    connection = get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute('SET XACT_ABORT ON')
        import_catalogue(cursor, items, pictures)
        stock = cursor.execute('''SELECT p.productId, COALESCE(SUM(i.quantity),0) FROM product p
            LEFT JOIN productinventory i ON i.productId=p.productId
            WHERE p.productId IN (13,14,15,18,22,24,25) GROUP BY p.productId ORDER BY p.productId''').fetchall()
        if args.apply:
            connection.commit()
        else:
            connection.rollback()
    except Exception:
        connection.rollback()
        raise
    finally:
        close_connection(connection, cursor)
    print('Applied' if args.apply else 'Validated and rolled back preview', '21 artwork records; seven active additions.')
    print('Prices and inventory preserved. Existing stock:', ', '.join(f'{row[0]}: {row[1]}' for row in stock))


if __name__ == '__main__':
    main()
