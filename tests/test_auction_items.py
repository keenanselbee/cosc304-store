"""SQL catalogue, lineup integrity and safe account-gated item presentation."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from pyodbc import IntegrityError
from app import app
from gruk.database.auction import join_event, showcase_items
from gruk.database.auction_catalogue import load_catalogue, import_catalogue, reorder_lineup, apply_lineup
from gruk.database.connection import get_connection
from support import DatabaseTest, read_rows


class AuctionItemTests(DatabaseTest):
    def test_catalogue_persists_deed_interest_and_unsold_copy(self):
        self.assertNotIn('big-friendly-greeting-device', {item['slug'] for item in showcase_items()})
        rows = {row[0]: row[1:] for row in read_rows(
            'SELECT slug,deedContent,npcInterest,unsoldComment FROM auction_item')}
        for item in load_catalogue():
            deed, interest, comment = rows[item['slug']]
            self.assertEqual(json.loads(deed) if deed else None, item.get('deed'))
            self.assertEqual(interest, item['npc_interest'])
            self.assertEqual(comment, item.get('unsold_comment'))
        previews = {item['slug']: item for item in showcase_items(include_manual=True)}
        self.assertIn('big-friendly-greeting-device', previews)
        for item in load_catalogue():
            if not item.get('enabled', True):
                continue
            self.assertEqual(previews[item['slug']].get('deed'), item.get('deed'))
            self.assertEqual(previews[item['slug']]['npc_interest'], item['npc_interest'])
            self.assertEqual(previews[item['slug']]['unsold_comment'], item.get('unsold_comment'))

    def test_preview_controls_and_selection_require_current_admin_role(self):
        self.assertEqual(self.client.get('/auction?item=ronni-the-witch').status_code, 403)
        self.authenticate_session()
        connection = get_connection()
        try:
            cursor = connection.cursor()
            event = cursor.execute('SELECT eventId FROM auction_event WHERE isOpen=1').fetchone()[0]
            cursor.execute('''INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance)
                              VALUES (?,?,'dozens',50,50)''', event, self.customer_id)
            connection.commit()
            self.assertIn(b'class="auction-admin-controls"', self.client.get('/auction').data)
            self.assertEqual(self.client.get('/auction?item=ronni-the-witch').status_code, 200)
            unobtainium = self.client.get('/auction?item=unobtainium').get_data(as_text=True)
            self.assertIn('id="preview-unobtainium"', unobtainium)
            self.assertIn('Visual preview only; no bid, charge or winnings.', unobtainium)
            wabbajack = self.client.get('/auction?item=wabbajack').get_data(as_text=True)
            self.assertIn('id="preview-wabbajack"', wabbajack)
            self.assertNotIn('id="auction-item-speech"', wabbajack)
            orbs = self.client.get('/auction?item=seven-wish-orbs').get_data(as_text=True)
            self.assertIn('id="preview-wish-dragon"', orbs)
            self.assertIn('Gruk wishes for orange juice.', orbs)
            self.assertIn('Ahhh, refreshing. Gruk get those to you. Eventually. Congratulations.', orbs)
            cursor.execute('UPDATE customer SET isAdmin=0 WHERE customerId=?', self.customer_id)
            connection.commit()
            self.assertNotIn(b'class="auction-admin-controls"', self.client.get('/auction').data)
            self.assertEqual(self.client.get('/auction?item=ronni-the-witch').status_code, 403)
            self.assertEqual(self.client.get('/auction?item=unobtainium').status_code, 403)
            self.assertEqual(self.client.get('/auction?item=wabbajack').status_code, 403)
            self.assertEqual(self.client.get('/auction?item=seven-wish-orbs').status_code, 403)
            # Even when the orbs are the public display, their controls stay private.
            lineup_flags = cursor.execute('SELECT isEnabled,eventId,itemId FROM auction_event_item').fetchall()
            try:
                cursor.execute('UPDATE auction_event_item SET isEnabled=0 WHERE itemId<>(SELECT itemId FROM auction_item WHERE slug=?)', 'seven-wish-orbs')
                connection.commit()
                self.assertIn(b'wish-summon-backdrop', self.client.get('/auction').data)
                self.assertNotIn(b'id="preview-wish-dragon"', self.client.get('/auction').data)
            finally:
                cursor.executemany('UPDATE auction_event_item SET isEnabled=? WHERE eventId=? AND itemId=?',
                                   [tuple(row) for row in lineup_flags])
                connection.commit()
            self.assertNotIn(b'id="preview-unobtainium"', self.client.get('/auction').data)
            self.assertEqual(self.client.get('/auction?item=unknown').status_code, 403)
            self.assertEqual(read_rows('SELECT balance FROM auction_participant WHERE customerId=?',
                                      [self.customer_id]), [(50,)])
        finally:
            connection.close()

    def test_import_preserves_ids_lineup_and_rolls_back_as_a_unit(self):
        before = read_rows('SELECT * FROM auction_item')
        lineup = read_rows('SELECT * FROM auction_event_item')
        dialogue = read_rows('SELECT * FROM auction_item_line ORDER BY itemId,lineNumber')
        event = read_rows('SELECT eventId FROM auction_event WHERE isOpen=1')[0][0]
        connection = get_connection()
        try:
            cursor = connection.cursor()
            import_catalogue(cursor, load_catalogue(), event)
            import_catalogue(cursor, load_catalogue(), event)
            self.assertEqual([tuple(row) for row in cursor.execute('SELECT * FROM auction_item')], before)
            self.assertEqual([tuple(row) for row in cursor.execute('SELECT * FROM auction_event_item')], lineup)
            self.assertEqual([tuple(row) for row in cursor.execute('SELECT * FROM auction_item_line ORDER BY itemId,lineNumber')], dialogue)
            items = load_catalogue()
            items[0]['name'] = 'An edited title'
            import_catalogue(cursor, items, event)
            with self.assertRaises(ValueError):
                import_catalogue(cursor, items, -1)
            connection.rollback()
        finally:
            connection.close()
        self.assertEqual(read_rows('SELECT * FROM auction_item'), before)
        self.assertEqual(read_rows('SELECT * FROM auction_item_line ORDER BY itemId,lineNumber'), dialogue)

    def test_reorder_preserves_content_flags_and_rolls_back(self):
        event = read_rows('SELECT eventId FROM auction_event WHERE isOpen=1')[0][0]
        lineup = read_rows('SELECT * FROM auction_event_item ORDER BY eventId,itemId')
        items_before = read_rows('SELECT * FROM auction_item ORDER BY itemId')
        slugs = [item['slug'] for item in load_catalogue()]
        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute('UPDATE auction_event_item SET isEnabled=0 WHERE eventId=? AND position=1', event)
            flags = [tuple(row) for row in cursor.execute(
                'SELECT itemId,isEnabled FROM auction_event_item WHERE eventId=? ORDER BY itemId', event)]
            # Swap occupied positions, leave unlisted items at the end and do
            # not let a later content import undo an explicitly chosen order.
            chosen = list(reversed(slugs[1:]))
            reorder_lineup(cursor, chosen, event)
            import_catalogue(cursor, load_catalogue(), event)
            actual = [row[0] for row in cursor.execute('''SELECT i.slug FROM auction_event_item q
                JOIN auction_item i ON i.itemId=q.itemId WHERE q.eventId=? ORDER BY q.position''', event)]
            self.assertEqual(actual, chosen + slugs[:1])
            self.assertEqual(flags, [tuple(row) for row in cursor.execute(
                'SELECT itemId,isEnabled FROM auction_event_item WHERE eventId=? ORDER BY itemId', event)])
            self.assertEqual(items_before, [tuple(row) for row in cursor.execute('SELECT * FROM auction_item ORDER BY itemId')])
            with self.assertRaises(ValueError):
                reorder_lineup(cursor, ['missing-item'], event)
            connection.rollback()
        finally:
            connection.rollback()
            connection.close()
        self.assertEqual(lineup, read_rows('SELECT * FROM auction_event_item ORDER BY eventId,itemId'))

    def test_explicit_lineup_adopts_flags_and_order_without_changing_items(self):
        event = read_rows('SELECT eventId FROM auction_event WHERE isOpen=1')[0][0]
        before = read_rows('SELECT * FROM auction_event_item ORDER BY itemId')
        items_before = read_rows('SELECT * FROM auction_item ORDER BY itemId')
        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute('UPDATE auction_event_item SET isEnabled=0 WHERE eventId=?', event)
            items = load_catalogue()
            reorder_lineup(cursor, list(reversed([item['slug'] for item in items])), event)
            apply_lineup(cursor, items, event)
            actual = list(cursor.execute('''SELECT i.slug FROM auction_event_item q
                JOIN auction_item i ON i.itemId=q.itemId WHERE q.eventId=? AND q.isEnabled=1
                ORDER BY q.position''', event))
            self.assertEqual([row[0] for row in actual], [item['slug'] for item in items if item.get('enabled', True)])
            self.assertEqual([tuple(row) for row in cursor.execute('SELECT * FROM auction_item ORDER BY itemId')], items_before)
        finally:
            connection.rollback(); connection.close()
        self.assertEqual(read_rows('SELECT * FROM auction_event_item ORDER BY itemId'), before)

    def test_lineup_foreign_keys_and_uniqueness(self):
        event, item, position, _ = read_rows('SELECT * FROM auction_event_item')[0]
        for values in ((event, item, position + 1), (event, 2147483647, position + 1),
                       (2147483647, item, position + 1)):
            connection = get_connection()
            try:
                with self.assertRaises(IntegrityError):
                    connection.cursor().execute('INSERT INTO auction_event_item(eventId,itemId,position) VALUES (?,?,?)', values)
            finally:
                connection.rollback()
                connection.close()

    def test_room_reads_sql_copy_and_requires_participation(self):
        self.assertEqual(self.client.get('/auction').status_code, 302)
        self.authenticate_session()
        self.assertEqual(self.client.get('/auction').status_code, 302)
        with app.test_request_context('/'):
            from flask import session
            username, version = read_rows('SELECT userid,authVersion FROM customer WHERE customerId=?', [self.customer_id])[0]
            session.update(customer_id=self.customer_id, authenticatedUser=username, auth_version=version)
            join_event('dozens')
        self.assertIn(b'Thundergrumble', self.client.get('/auction').data)
        ronni = self.client.get('/auction?item=ronni-the-witch').get_data(as_text=True)
        self.assertIn('data-presentation="seated"', ronni)
        self.assertIn('id="auction-item-speech"', ronni)
        self.assertIn('Thou hast mistaken my presence', ronni)
        self.assertNotIn('class="item-lightning"', ronni)
        orbs = self.client.get('/auction?item=seven-wish-orbs').get_data(as_text=True)
        self.assertIn('Seven Orbs of Questionable Wishes', orbs)
        self.assertIn('cannot wish for refund', orbs)
        for stars in range(1, 8):
            self.assertEqual(orbs.count(f'data-stars="{stars}"'), 1)
        self.assertEqual(read_rows("SELECT COUNT(*) FROM auction_item WHERE slug='seven-wish-orbs'"), [(1,)])
        self.assertEqual(read_rows('''SELECT COUNT(*) FROM auction_event_item q JOIN auction_item i
                                     ON i.itemId=q.itemId WHERE i.slug='seven-wish-orbs' ''') , [(1,)])
        self.assertIn(b'Thundergrumble', self.client.get('/auction?item=unknown').data)
        connection = get_connection()
        try:
            flags = connection.cursor().execute('SELECT isEnabled,eventId,itemId FROM auction_event_item').fetchall()
            connection.cursor().execute("UPDATE auction_item SET itemName=?, introduction=?, imagePath=? WHERE slug='thundergrumble'",
                                        '<img src=x onerror=alert(1)>', '<script>bad()</script>', 'https://invalid.example/item.png')
            connection.cursor().execute("UPDATE auction_item_line SET lineText=? WHERE cue='reply'",
                                        "</script><script>bad()</script>'")
            connection.commit()
            ronni_html = self.client.get('/auction?item=ronni-the-witch').get_data(as_text=True)
            self.assertNotIn('<script>bad()', ronni_html)
            self.assertIn(r'\u003cscript\u003e', ronni_html)
            html = self.client.get('/auction').get_data(as_text=True)
            self.assertIn('&lt;img src=x onerror=alert(1)&gt;', html)
            self.assertNotIn('<script>bad()', html)
            self.assertNotIn('https://invalid.example', html)
            connection.cursor().execute('UPDATE auction_event_item SET isEnabled=0')
            connection.commit()
            html = self.client.get('/auction').get_data(as_text=True)
            self.assertIn('Awaiting auction', html)
            self.assertNotIn('id="auction-speech"', html)
        finally:
            connection.cursor().executemany('UPDATE auction_event_item SET isEnabled=? WHERE eventId=? AND itemId=?',
                                           [tuple(row) for row in flags])
            event = read_rows('SELECT eventId FROM auction_event WHERE isOpen=1')[0][0]
            import_catalogue(connection.cursor(), load_catalogue(), event)
            connection.commit()
            connection.close()

    def test_catalogue_rejects_unsafe_assets_unknown_effects_and_duplicate_slugs(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / 'items.json'
            for changes in ({'image': '../secrets.png'}, {'image': 'https://example.com/image.png'},
                            {'effect': 'javascript'}, {'display_height': 999}, {'kind': 'Anything'},
                            {'presentation': 'arbitrary'}, {'speaker': 'X' * 81},
                            {'speaker': 'Ronni', 'lines': [{'cue': 'script', 'text': 'Bad'}]}):
                items = load_catalogue()
                items[0].update(changes)
                path.write_text(json.dumps(items), encoding='utf-8')
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    load_catalogue(path)
            items = load_catalogue() * 2
            path.write_text(json.dumps(items), encoding='utf-8')
            with self.assertRaises(ValueError):
                load_catalogue(path)
