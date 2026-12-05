"""Authoritative fantasy-store fixtures, used only for fresh setup and explicit reset."""

from datetime import datetime
from pathlib import Path
from gruk.database.accounts import gruk_password
from gruk.database.shop_catalogue import SELLABLE_CATEGORIES, load_catalogue

ROOT = Path(__file__).resolve().parents[2]
# id, name, elf ears, category, description, image stem
CATALOGUE = [
    (1, "Gruk's Slightly Used War Axe", 40, 'Weapons',
     'A sturdy iron axe with a wrapped handle and a few stories in the blade. Previous owner no longer needs it.',
     'slightly-used-war-axe'),
    (2, 'The Bigger Argument', 75, 'Weapons',
     'A heavy double-headed war axe for when the smaller axe fails to make your point. Requires both hands and considerable confidence.',
     'the-bigger-argument'),
    (3, 'Politely Dented Shield', 30, 'Armour',
     'A round wooden shield with an iron rim. Every dent is proof it was standing between someone and a problem.',
     'politely-dented-shield'),
    (4, 'Helmet of Almost Wisdom', 25, 'Armour',
     'A solid iron helmet that protects your head while you continue making the same decisions.',
     'helmet-of-almost-wisdom'),
    (5, 'Boots of Strategic Retreat', 20, 'Armour',
     'Thick leather boots for long journeys and sudden changes of plan. Gruk calls it tactical walking.',
     'boots-of-strategic-retreat'),
    (6, 'Suspicious Red Potion', 10, 'Potions',
     'A corked bottle of bright red liquid with a very confident health symbol. Probably health. Definitely red.',
     'suspicious-red-potion'),
    (7, 'Blue Thinking Juice', 15, 'Potions',
     'A blue potion favoured by spellcasters. Gruk tried some once. Had two thoughts. Did not enjoy it.',
     'blue-thinking-juice'),
    (8, 'Bottled Bad Idea', 12, 'Potions',
     'A fizzy green potion with a crooked warning label. For adventurers who believe reading instructions ruins the surprise.',
     'bottled-bad-idea'),
    (9, 'Goblin Pocket Hammer', 18, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (10, 'Rusty Throwing Knife', 15, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (11, "Apprentice's Bent Wand", 22, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (12, 'Moth-Eaten Mage Robe', 24, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (13, 'Secondhand Chainmail', 28, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (14, 'Goblin Lockpick Set', 9, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (15, 'Dragonproof Mittens', 16, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (16, 'Wobbly Spear', 25, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (17, 'Spare Troll Tooth', 7, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (18, 'Cracked Crystal Ball', 30, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (19, "Gruk's Sharpening Stone", 6, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (20, 'Suspiciously Strong Rope', 12, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (21, 'Dungeon Bedroll', 14, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (22, 'Potion of Loud Snoring', 8, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (23, 'Ogre-Sized Mug', 10, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (24, 'Slightly Cursed Compass', 19, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (25, 'Goblin Lantern', 17, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (26, 'Emergency Smoke Flask', 11, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (27, 'Rusty Bear Trap', 21, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (28, 'Lucky Bone Charm', 4, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None),
    (29, 'Almost Eternal Torch', 8, 'Past Stock',
     "From Gruk's older stock. No longer offered in the shop.",
     None)]

# Content changes are fresh-seed data, not migrations or automatic startup imports.
_expanded = {item['id']: item for item in load_catalogue()}
CATALOGUE = [(number, name, price, _expanded[number]['category'],
              _expanded[number]['description'], Path(_expanded[number]['image']).stem)
             if number in _expanded else (number, name, price, category, description, stem)
             for number, name, price, category, description, stem in CATALOGUE]

# Fictional local demo profiles; migrations hash these passwords before setup commits.
# first, last, email, phone, address, city, state, postal code, country, user, password
CUSTOMERS = [
    ('Gruk', 'Bargaintusk', 'gruk@example.com', '555-0108', '8 Anvil Lane',
     'Stonefang', 'Ironlands', 'GG8 001', 'Orc Territories', 'gruk', None),
    ('Grog', 'Stonefist', 'grog@example.com', '555-0102', '2 Hammer Road',
     'Stonefang', 'Ironlands', 'GG8 002', 'Orc Territories', 'grog', 'ale'),
    ('Cinder', 'Ashscale', 'cinder@example.com', '555-0103', '3 Ember Way',
     'Ashfall', 'Firelands', 'GG8 003', 'Dragon Territories', 'cinder', 'ember'),
    ('Drog', 'Mossback', 'drog@example.com', '555-0104', '4 Moss Lane',
     'Bogreach', 'Marshlands', 'GG8 004', 'Troll Territories', 'drog', 'moss'),
    ('Elara', 'Nightveil', 'elara@example.com', '555-0105', '5 Lantern Row',
     'Duskhaven', 'Shadowlands', 'GG8 005', 'Free Cities', 'elara', 'lantern'),
]
# Customer, date, (product, quantity). Prices and totals derive from this seed catalogue.
ORDERS = [
    (1, '2026-10-15 10:25:55', [(1, 1), (5, 2), (10, 1)]),
    (2, '2026-10-16 18:00:00', [(5, 5)]),
    (3, '2026-10-15 03:30:22', [(6, 2), (7, 3)]),
    (2, '2026-10-17 05:45:11', [(3, 4), (8, 3), (13, 3), (28, 2), (29, 4)]),
    (5, '2026-10-15 10:25:55', [(5, 4), (19, 2), (20, 3)]),
]
STOCK = [(1, 5), (2, 10), (3, 3), (4, 2), (5, 6),
         (6, 3), (7, 1), (8, 0), (9, 2), (10, 3)]


def load_pictures():
    """Validate all required artwork before any seed records are inserted."""
    pictures = {}
    for product_id, name, price, category, description, stem in CATALOGUE:
        if len(name) > 40 or len(description) > 1000:
            raise ValueError('Seed text exceeds schema limits')
        if stem:
            url = f'images/products/{stem}.png'
            item = ROOT / 'static' / url
            portrait = ROOT / 'static/images/products' / f'{stem}-gruk.png'
            if not item.is_file() or (category in SELLABLE_CATEGORIES and not portrait.is_file()):
                raise ValueError(f'Missing seed artwork for {name}')
            pictures[product_id] = (url, portrait.read_bytes() if category in SELLABLE_CATEGORIES else None)
        else:
            pictures[product_id] = (None, None)
    return pictures


def seed_store(cursor):
    """Populate newly created tables. Caller owns the all-or-nothing transaction."""
    admin_password = gruk_password()
    pictures = load_pictures()
    categories = {}
    for category in (*SELLABLE_CATEGORIES, 'Past Stock'):
        cursor.execute('INSERT INTO category(categoryName) OUTPUT INSERTED.categoryId VALUES (?)', category)
        categories[category] = cursor.fetchone()[0]
    for expected_id, name, price, category, description, stem in CATALOGUE:
        url, data = pictures[expected_id]
        cursor.execute('''INSERT INTO product(productName, productPrice, categoryId,
                          productDesc, productImageURL, productImage)
                          OUTPUT INSERTED.productId VALUES (?, ?, ?, ?, ?, ?)''',
                       [name, price, categories[category], description, url, data])
        if cursor.fetchone()[0] != expected_id:
            raise ValueError('Seed requires fresh product identities')
    for profile in CUSTOMERS:
        if profile[-2] == 'gruk':
            profile = (*profile[:-1], admin_password)
        cursor.execute('''INSERT INTO customer(firstName, lastName, email, phonenum,
                          address, city, state, postalCode, country, userid, password)
                          VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''', profile)
    cursor.execute("INSERT INTO warehouse(warehouseName) VALUES ('Gruk''s Stockroom')")
    prices = {item[0]: item[2] for item in CATALOGUE}
    for product_id, quantity in STOCK:
        cursor.execute('INSERT INTO productinventory(productId, warehouseId, quantity, price) VALUES (?, 1, ?, ?)',
                       [product_id, quantity, prices[product_id]])
    for customer_id, date, items in ORDERS:
        address = CUSTOMERS[customer_id - 1][4:9]
        total = sum(prices[product_id] * quantity for product_id, quantity in items)
        cursor.execute('''INSERT INTO ordersummary(customerId, orderDate, totalAmount,
                          shiptoAddress, shiptoCity, shiptoState, shiptoPostalCode, shiptoCountry)
                          OUTPUT INSERTED.orderId VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                       [customer_id, datetime.fromisoformat(date), total, *address])
        order_id = cursor.fetchone()[0]
        for product_id, quantity in items:
            cursor.execute('INSERT INTO orderproduct(orderId, productId, quantity, price) VALUES (?, ?, ?, ?)',
                           [order_id, product_id, quantity, prices[product_id]])
