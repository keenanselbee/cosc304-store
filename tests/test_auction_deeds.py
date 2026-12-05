"""Deed generation cannot create awards, rewrite history, or bypass ownership."""
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import unittest
from unittest.mock import patch

from flask import g, session
from PIL import Image

from app import app
from gruk.auction import deeds
from gruk.auction.rehearsal import RehearsalRoom
from gruk.database.auction_catalogue import load_catalogue
from gruk.routes.auction_live import ActionGuard


class AuctionDeedTests(unittest.TestCase):
    def setUp(self):
        self.now = 1796256000000
        self.item = next(item for item in load_catalogue() if item['slug'] == 'thundergrumble')
        self.alice = dict(id='customer:1', name='Alice', balance=100, starting_ears=100, is_admin=False)
        self.bob = dict(self.alice, id='customer:2', name='Bob')
        self.admin = dict(self.alice, id='customer:99', name='Gruk', is_admin=True)
        self.room = RehearsalRoom([self.item], clock=lambda: self.now)
        self.room.settings['difficulty'] = 'off'
        config = patch.dict(app.config, AUCTION_BACKEND='rehearsal', PRODUCTION=False, RATE_LIMIT_ENABLED=False)
        extensions = patch.dict(app.extensions, auction_backend=self.room, auction_action_guard=ActionGuard())
        config.start()
        extensions.start()
        self.addCleanup(config.stop)
        self.addCleanup(extensions.stop)

    def get(self, path, actor=None, **request_options):
        actor = self.alice if actor is None else actor
        with app.test_request_context(path, **request_options):
            session['csrf_token'] = 'deed-test-csrf'
            g.store_user = (dict(id=int(actor['id'].split(':')[1]), username=actor['name'],
                                 is_admin=actor['is_admin']) if actor else None)
            g.auction_participant = dict(id='fixture', name=actor.get('name', ''), balance=100, starting_ears=100) if actor else None
            response = app.full_dispatch_request()
            response.direct_passthrough = False
            response.get_data()
            return response

    def presence(self):
        self.room.update_presence(self.alice, dict(tab_id='deed-test-tab', visible=True,
                                                   generation=self.room.generation), 'session-one')

    def advance(self):
        self.now = self.room.deadline
        self.presence()
        self.room.tick()

    def win(self):
        self.presence()
        self.advance()
        self.advance()
        self.room.perform_action(self.alice, dict(action='bid', request_id='deed-bid-request',
            generation=1, round_id=1, amount=25))
        self.advance()
        return self.room.results[0]

    def test_png_and_text_use_saved_award_despite_query_forgery_and_account_rename(self):
        result = self.win()
        before = deepcopy(result)
        self.alice['name'] = 'Renamed Alice'
        self.presence()
        self.room.items[0]['deed']['origin'] = 'Later catalogue edit'
        response = self.get('/auction/live/winnings/1/deed.png?name=Mallory&paid=0&image=secret.txt&download=1')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, 'image/png')
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertIn('attachment;', response.headers['Content-Disposition'])
        with Image.open(BytesIO(response.get_data())) as image:
            self.assertEqual(image.size, (2048, 3072))
            description = image.info['Description']
            self.assertIn('owner: Alice', description)
            self.assertIn('paid: 25', description)
            self.assertIn('awarded: December 3, 2026', description)
            self.assertIn(before['item']['deed']['origin'], description)
            self.assertIn('REHEARSAL - SIMULATED AWARD', description)
            self.assertNotIn('Mallory', description)
        page = self.get('/auction/live/winnings/1/deed')
        self.assertIn('Download PNG', page.get_data(as_text=True))
        self.assertIn('src="/auction/live/winnings/1/deed-full.webp"', page.get_data(as_text=True))
        self.assertIn('href="/auction/live/winnings/1/deed.png?download=1"', page.get_data(as_text=True))
        self.assertNotIn('src="/auction/live/winnings/1/deed.png"', page.get_data(as_text=True))
        self.assertNotIn('Read deed text', page.get_data(as_text=True))
        self.assertIn('<dd>Alice</dd>', page.get_data(as_text=True))
        self.assertEqual(self.room.results[0], before)
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 75)
        self.assertEqual(response.get_data(), self.get('/auction/live/winnings/1/deed.png').get_data())

    def test_saved_sql_mode_controls_deed_label_and_separate_render_cache(self):
        result = self.win()
        rehearsal = deeds.render_deed(result)
        saved = dict(result, simulation=False, deed_id='GRUK-0123456789ABCDEF0123456789ABCDEF')
        self.assertFalse(deeds.deed_details(saved)['simulation'])
        rendered = deeds.render_deed(saved)
        self.assertNotEqual(rendered, rehearsal)
        with Image.open(BytesIO(rendered)) as image:
            self.assertNotIn('CLASS AUCTION', image.info['Description'])
            self.assertNotIn('FICTIONAL', image.info['Description'])
            self.assertNotIn('REHEARSAL', image.info['Description'])
        with Image.open(BytesIO(rehearsal)) as image:
            self.assertIn('REHEARSAL - SIMULATED AWARD', image.info['Description'])

    def test_cached_png_and_preview_still_require_current_ownership(self):
        self.win()
        self.assertEqual(self.get('/auction/live/winnings/1/deed.png').status_code, 200)
        self.assertEqual(self.get('/auction/live/winnings/1/deed.webp').status_code, 200)
        self.assertEqual(self.get('/auction/live/winnings/1/deed-full.webp').status_code, 200)
        for actor, status in [(self.bob, 404), ({}, 401)]:
            for suffix in ('deed', 'deed.png', 'deed.webp', 'deed-full.webp'):
                with patch('gruk.routes.auction_live.render_deed') as render:
                    response = self.get('/auction/live/winnings/1/' + suffix, actor)
                    self.assertEqual(response.status_code, status)
                    render.assert_not_called()
        self.assertEqual(self.get('/auction/live/winnings/999/deed').status_code, 404)

    def test_loot_gallery_queues_only_owned_deeds_before_purchases(self):
        award = deepcopy(self.win())
        self.room.results.append(dict(award, round_id=2, winner_id=self.bob['id'], winner_name='Private Bob'))
        with patch('gruk.routes.listorder.get_connection') as database:
            database.return_value.cursor.return_value.execute.return_value.fetchall.return_value = []
            response = self.get('/listorder')
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertLess(html.index('<h2 id="winnings">'), html.index('<h2 id="purchases">'))
        self.assertIn('js/deed-previews.js', html)
        self.assertIn('data-deed-preview="/auction/live/winnings/1/deed.webp"', html)
        self.assertNotIn('src="/auction/live/winnings/1/deed.webp"', html)
        self.assertNotIn('/auction/live/winnings/2/deed', html)
        self.assertNotIn('Private Bob', html)

    def test_webp_preview_is_small_private_and_uses_the_same_saved_award(self):
        before = deepcopy(self.win())
        response = self.get('/auction/live/winnings/1/deed.webp?name=Mallory&paid=0&download=1')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, 'image/webp')
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertNotIn('attachment', response.headers.get('Content-Disposition', ''))
        with Image.open(BytesIO(response.get_data())) as image:
            self.assertEqual(image.size, (512, 768))
            self.assertEqual(image.format, 'WEBP')
        self.assertLess(len(response.get_data()), 1000000)
        self.assertEqual(response.get_data(), deeds.render_deed(before, variant='preview'))
        self.assertEqual(self.room.results[0], before)
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 75)

    def test_full_webp_preserves_resolution_saved_award_and_download_separation(self):
        before = deepcopy(self.win())
        self.room.items[0]['deed']['origin'] = 'Changed catalogue copy'
        response = self.get('/auction/live/winnings/1/deed-full.webp?name=Mallory&paid=0&download=1')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, 'image/webp')
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertNotIn('attachment', response.headers.get('Content-Disposition', ''))
        with Image.open(BytesIO(response.get_data())) as image:
            self.assertEqual(image.size, (2048, 3072))
            self.assertEqual(image.format, 'WEBP')
        self.assertEqual(response.get_data(), deeds.render_deed(before, variant='display'))
        self.assertLess(len(response.get_data()), len(deeds.render_deed(before)))
        self.assertEqual(self.room.results[0], before)
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 75)

    def test_room_reset_preserves_deed_and_duplicate_settlement_does_not_issue_another(self):
        result = deepcopy(self.win())
        self.room.tick()
        self.room.perform_action(self.admin, dict(action='reset_room', generation=1, request_id='deed-reset-request'))
        self.advance()
        self.advance()
        self.assertEqual(self.room.owned_deed(self.alice, 1), result)
        self.assertEqual(len(self.room.results), 1)
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 75)

    def test_vanished_unsold_and_items_without_deed_have_no_deed_link(self):
        result = deepcopy(self.win())
        self.room.results = [dict(result, round_id=2, outcome='vanished', charge=0),
                             dict(result, round_id=3, outcome='unsold', winner_id=None, charge=0),
                             dict(result, round_id=4)]
        self.room.results[-1].pop('deed_id')
        for number in (2, 3, 4):
            for suffix in ('deed', 'deed.webp', 'deed-full.webp'):
                self.assertEqual(self.get(f'/auction/live/winnings/{number}/{suffix}').status_code, 404)
        rows = self.get('/auction/live/winnings').json['winnings']
        self.assertTrue(all(row['deed_url'] is None for row in rows))

    def test_render_failure_never_changes_sale_or_charges_again(self):
        result = deepcopy(self.win())
        with patch('gruk.routes.auction_live.render_deed', side_effect=OSError('fixture render failure')):
            with self.assertLogs(app.logger, level='ERROR'):
                self.assertEqual(self.get('/auction/live/winnings/1/deed.png').status_code, 503)
        self.assertEqual(self.room.results[0], result)
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 75)
        self.assertEqual(self.get('/auction/live/winnings/1/deed.png').status_code, 200)

    def test_sample_requires_admin_and_creates_no_award(self):
        self.assertEqual(self.get('/auction/live/deeds/sample').status_code, 403)
        self.assertEqual(self.get('/auction/live/deeds/sample.png').status_code, 403)
        self.assertEqual(self.get('/auction/live/deeds/sample.webp').status_code, 403)
        page = self.get('/auction/live/deeds/sample', self.admin)
        self.assertEqual(page.status_code, 200)
        self.assertIn('Sample details only', page.get_data(as_text=True))
        self.assertIn('/auction/live/deeds/sample.png?download=1', page.get_data(as_text=True))
        self.assertIn('src="/auction/live/deeds/sample.webp"', page.get_data(as_text=True))
        response = self.get('/auction/live/deeds/sample.webp', self.admin)
        self.assertEqual(response.mimetype, 'image/webp')
        with Image.open(BytesIO(response.get_data())) as image:
            self.assertEqual(image.size, (2048, 3072))
        self.assertEqual(self.room.results, [])

    def test_concurrent_admin_grant_is_one_free_owned_award_and_preserves_live_round(self):
        self.presence()
        self.advance()
        self.advance()
        self.room.perform_action(self.alice, dict(action='bid', request_id='grant-live-bid',
            generation=1, round_id=1, amount=25))
        before = deepcopy(self.room.round)
        payload = dict(action='grant_item', slug='thundergrumble', generation=1,
                       request_id='grant-repeat-request', winner_id=self.bob['id'], charge=99)
        with ThreadPoolExecutor(max_workers=4) as pool:
            replies = list(pool.map(lambda _: self.room.perform_action(self.admin, payload), range(4)))
        award = replies[0]['award']
        self.assertTrue(all(reply['award'] == award for reply in replies))
        self.assertEqual(len(self.room.results), 1)
        self.assertEqual(award['winner_id'], self.admin['id'])
        self.assertEqual(award['source'], 'admin_grant')
        self.assertEqual(award['charge'], 0)
        self.assertEqual(self.room.round, before)
        self.assertEqual(self.room.phase, 'bidding')
        self.assertEqual(self.room.people[self.admin['id']]['balance'], 100)
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 100)
        number = award['round_id']
        self.assertEqual(self.get(f'/auction/live/winnings/{number}/deed', self.bob).status_code, 404)
        response = self.get(f'/auction/live/winnings/{number}/deed', self.admin)
        self.assertIn('Host gift; no ears charged', response.get_data(as_text=True))
        with Image.open(BytesIO(deeds.render_deed(award))) as image:
            self.assertIn('grant: True', image.info['Description'])
        self.advance()
        self.assertEqual(self.room.people[self.alice['id']]['balance'], 75)
        self.assertNotEqual(self.room.results[-1]['deed_id'], award['deed_id'])
        self.room.perform_action(self.admin, dict(action='reset_room', generation=1, request_id='grant-reset-request'))
        self.advance()
        self.advance()
        self.assertEqual(self.room.perform_action(self.admin, payload)['award'], award)
        self.assertEqual(len(self.room.results), 2)
        self.advance()
        self.assertGreater(self.room.sequence, number)

    def test_grant_action_enforces_current_admin_csrf_and_catalogue(self):
        payload = dict(action='grant_item', slug='thundergrumble', generation=1, request_id='grant-http-request')
        path = '/auction/live/action'
        self.assertEqual(self.get(path, self.admin, method='POST', json=payload).status_code, 403)
        options = dict(method='POST', json=payload, headers={'X-CSRF-Token': 'deed-test-csrf'})
        self.assertEqual(self.get(path, self.alice, **options).status_code, 403)
        self.assertEqual(self.get(path, {}, **options).status_code, 401)
        self.assertEqual(self.room.results, [])
        response = self.get(path, self.admin, **options)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['award']['winner_id'], self.admin['id'])
        self.assertEqual(self.get(path, dict(self.admin, is_admin=False), **options).status_code, 403)
        for slug in ('missing-item', 'unobtainium'):
            if slug == 'unobtainium':
                self.room.items.append(next(item for item in load_catalogue() if item['slug'] == slug))
            options['json'] = dict(payload, slug=slug, request_id='grant-invalid-' + slug)
            self.assertEqual(self.get(path, self.admin, **options).status_code, 422)
        self.assertEqual(len(self.room.results), 1)

    def test_long_and_accented_names_fit_and_unsupported_glyphs_are_not_silently_replaced(self):
        result = deepcopy(self.win())
        for name in ('W' * 24, "Élodie O'Neill"):
            result['winner_name'] = name
            with Image.open(BytesIO(deeds.render_deed(result))) as image:
                self.assertIn('owner: ' + name, image.info['Description'])
        result['winner_name'] = '王小明'
        with self.assertRaisesRegex(Exception, 'another deed font'):
            deeds.render_deed(result)

    def test_catalogue_rejects_unsafe_paths_and_unbounded_copy(self):
        for field, value in [('artwork', '../secrets.png'), ('template', 'unknown'), ('origin', 'x' * 181)]:
            with self.subTest(field=field):
                content = dict(self.item['deed'], **{field: value})
                with self.assertRaises(ValueError):
                    deeds.validate_content(content)

    def test_all_collectibles_render_deeds_and_keep_saved_delivery_copy(self):
        items = load_catalogue()
        self.room.items = items
        self.assertEqual(sum('deed' in item for item in items), 9)
        self.assertNotIn('deed', next(item for item in items if item['slug'] == 'unobtainium'))
        for item in items:
            if item['slug'] == 'unobtainium':
                continue
            with self.subTest(item=item['slug']):
                award = self.room.perform_action(self.admin, dict(action='grant_item', slug=item['slug'],
                    generation=1, request_id='all-deeds-' + item['slug']))['award']
                award['winner_name'] = 'W' * 24
                with Image.open(BytesIO(deeds.render_deed(award))) as image:
                    self.assertEqual(image.size, (2048, 3072))
                    self.assertIn(item['deed']['origin'], image.info['Description'])
                    if 'delivery' in item['deed']:
                        self.assertNotIn('Retrieval pending', image.info['Description'])
                        self.assertIn('Gruk will find them', image.info['Description'])
                with Image.open(BytesIO(deeds.render_deed(award, variant='preview'))) as image:
                    self.assertEqual(image.size, (512, 768))
                if 'delivery' in item['deed']:
                    item['deed']['delivery']['status'] = 'Later edit'
                    saved = self.room.owned_deed(self.admin, award['round_id'])
                    self.assertEqual(saved['item']['deed']['delivery']['status'], 'Retrieval pending')
                    html = self.get(f'/auction/live/winnings/{award["round_id"]}/deed', self.admin).get_data(as_text=True)
                    self.assertNotIn('Retrieval pending', html)
                    self.assertIn('Gruk will find them', html)
                    self.assertNotIn('Later edit', html)

    def test_compact_template_is_saved_with_award_and_legacy_layout_remains_supported(self):
        cube = next(item for item in load_catalogue() if item['slug'] == 'affectionate-cube')
        self.room.items = [cube]
        award = self.room.perform_action(self.admin, dict(action='grant_item', slug=cube['slug'],
            generation=1, request_id='compact-layout-snapshot'))['award']
        self.assertEqual(award['item']['deed']['template'], deeds.COMPACT_TEMPLATE)
        preview = deeds.render_deed(award, variant='preview')
        cube['deed']['template'] = deeds.TEMPLATE
        saved = self.room.owned_deed(self.admin, award['round_id'])
        self.assertEqual(saved['item']['deed']['template'], deeds.COMPACT_TEMPLATE)
        self.assertEqual(preview, deeds.render_deed(saved, variant='preview'))
        # Previously awarded compact objects can still use the original layout.
        legacy = deepcopy(saved)
        legacy['item']['deed']['template'] = deeds.TEMPLATE
        self.assertNotEqual(preview, deeds.render_deed(legacy, variant='preview'))
        with Image.open(BytesIO(deeds.render_deed(saved))) as image:
            self.assertNotIn('Gruk did fancy bits', image.info['Description'])
        orbs = next(item['deed'] for item in load_catalogue() if item['slug'] == 'seven-wish-orbs')
        with self.assertRaisesRegex(ValueError, 'Delivery notes require'):
            deeds.validate_content(dict(orbs, template=deeds.COMPACT_TEMPLATE))

    def test_delivery_notes_reject_unknown_fields_and_unbounded_text(self):
        content = next(item['deed'] for item in load_catalogue() if item['slug'] == 'seven-wish-orbs')
        for field, value in [('status', 'x' * 33), ('arrangement', '\nInjected'), ('unknown', 'value')]:
            altered = deepcopy(content)
            altered['delivery'][field] = value
            with self.assertRaises(ValueError):
                deeds.validate_content(altered)

    def test_busy_renderer_returns_retry_without_changing_award(self):
        result = deepcopy(self.win())
        deeds.RENDER_SLOTS.acquire()
        deeds.RENDER_SLOTS.acquire()
        try:
            for suffix in ('deed.png', 'deed.webp', 'deed-full.webp'):
                response = self.get('/auction/live/winnings/1/' + suffix)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.headers['Retry-After'], '2')
        finally:
            deeds.RENDER_SLOTS.release()
            deeds.RENDER_SLOTS.release()
        self.assertEqual(self.room.results[0], result)


if __name__ == '__main__':
    unittest.main()
