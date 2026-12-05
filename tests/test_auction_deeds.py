"""Pure deed rendering plus HTTP reads of real SQL awards."""
from copy import deepcopy
from io import BytesIO
import os
import unittest
from unittest.mock import patch

from flask import g, session
from PIL import Image

from app import app
from auction_sql_fixture import SqlFixture
from gruk.auction import deeds, sql_backend as backend
from gruk.auction.contracts import AuctionError
from gruk.auction.deed_queue import sample_result
from gruk.database.auction_catalogue import load_catalogue
from gruk.routes.auction_live import ActionGuard


def saved_award(slug='thundergrumble'):
    return dict(item=deepcopy(next(i for i in load_catalogue() if i['slug'] == slug)),
                round_id=1, award_id=1, outcome='sold', winner_id='customer:1',
                winner_name='Alice', charge=25, settled_at=1796256000000,
                deed_id='GRUK-0123456789ABCDEF0123456789ABCDEF')


class DeedRenderingTests(unittest.TestCase):
    def setUp(self):
        self.item = saved_award()['item']

    def win(self):
        return saved_award()

    def test_only_explicit_samples_have_a_watermark_and_separate_cache(self):
        saved = saved_award()
        sample = dict(saved, sample=True)
        rendered = deeds.render_deed(saved)
        preview = deeds.render_deed(sample)
        self.assertNotEqual(rendered, preview)
        with Image.open(BytesIO(rendered)) as image:
            self.assertIn('owner: Alice', image.info['Description'])
            for word in ('REHEARSAL', 'SAMPLE', 'FICTIONAL', 'CLASS AUCTION'):
                self.assertNotIn(word, image.info['Description'])
        with Image.open(BytesIO(preview)) as image:
            self.assertIn('SAMPLE - NOT AN AWARD', image.info['Description'])
        self.assertTrue(deeds.deed_details(sample_result())['sample'])
        self.assertFalse(deeds.deed_details(saved)['sample'])

    def test_all_collectibles_render_png_and_both_webp_sizes(self):
        items = [item for item in load_catalogue() if 'deed' in item]
        self.assertEqual(len(items), 10)
        for item in items:
            with self.subTest(item=item['slug']):
                award = saved_award(item['slug'])
                award['winner_name'] = 'W' * 24
                png = deeds.render_deed(award)
                with Image.open(BytesIO(png)) as image:
                    self.assertEqual(image.size, (2048, 3072))
                    self.assertIn(item['deed']['origin'], image.info['Description'])
                    if 'delivery' in item['deed']:
                        self.assertNotIn('Retrieval pending', image.info['Description'])
                        self.assertIn('Gruk will find them', image.info['Description'])
                for variant, size in [('preview', (512, 768)), ('display', (2048, 3072))]:
                    data = deeds.render_deed(award, variant=variant)
                    with Image.open(BytesIO(data)) as image:
                        self.assertEqual(image.format, 'WEBP')
                        self.assertEqual(image.size, size)
                    self.assertLess(len(data), len(png))

    def test_compact_and_older_saved_layouts_remain_supported(self):
        saved = saved_award('affectionate-cube')
        self.assertEqual(saved['item']['deed']['template'], deeds.COMPACT_TEMPLATE)
        compact = deeds.render_deed(saved, variant='preview')
        older = deepcopy(saved)
        older['item']['deed']['template'] = deeds.TEMPLATE
        self.assertNotEqual(compact, deeds.render_deed(older, variant='preview'))
        orbs = saved_award('seven-wish-orbs')['item']['deed']
        with self.assertRaisesRegex(ValueError, 'Delivery notes require'):
            deeds.validate_content(dict(orbs, template=deeds.COMPACT_TEMPLATE))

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

    def test_delivery_notes_reject_unknown_fields_and_unbounded_text(self):
        content = next(item['deed'] for item in load_catalogue() if item['slug'] == 'seven-wish-orbs')
        for field, value in [('status', 'x' * 33), ('arrangement', '\nInjected'), ('unknown', 'value')]:
            altered = deepcopy(content)
            altered['delivery'][field] = value
            with self.assertRaises(ValueError):
                deeds.validate_content(altered)


class SqlDeedHttpTests(unittest.TestCase):
    def setUp(self):
        self.fixture = SqlFixture(os.environ['DB_NAME'])
        self.addCleanup(self.fixture.close)
        self.core = self.fixture.core
        self.alice, self.bob, self.admin = self.core.actors
        config = patch.dict(app.config, AUCTION_BACKEND='sql', PRODUCTION=False, RATE_LIMIT_ENABLED=False)
        extensions = patch.dict(app.extensions, auction_backend=backend, auction_action_guard=ActionGuard())
        config.start()
        extensions.start()
        self.addCleanup(config.stop)
        self.addCleanup(extensions.stop)

    def get(self, path, actor=None):
        actor = self.alice if actor is None else actor
        with app.test_request_context(path):
            session['csrf_token'] = 'deed-test-csrf'
            g.store_user = (dict(id=int(actor['id'].split(':')[1]), username=actor['name'],
                                is_admin=actor['is_admin']) if actor else None)
            response = app.full_dispatch_request()
            response.direct_passthrough = False
            response.get_data()
            return response

    def win(self, slug='thundergrumble'):
        round_id = self.core.open_round(slug)
        self.core.bid(self.alice, 25, round_id)
        self.core.close_bidding()
        backend.tick()
        award = backend.get_winnings(self.alice)[0]
        self.url = f'/auction/live/awards/{award["award_id"]}'
        return award

    def test_saved_owner_and_content_ignore_query_forgery_and_account_rename(self):
        award = self.win('seven-wish-orbs')
        self.core.sql('UPDATE customer SET userid=? WHERE customerId=?', 'new'+self.alice['name'][3:],
                      int(self.alice['id'].split(':')[1]))
        before = self.core.snapshot()
        response = self.get(self.url + '/deed.png?name=Mallory&paid=0&image=secret.txt&download=1')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertIn('attachment;', response.headers['Content-Disposition'])
        with Image.open(BytesIO(response.data)) as image:
            self.assertIn('owner: '+award['winner_name'], image.info['Description'])
            self.assertIn('paid: 25', image.info['Description'])
            self.assertNotIn('Mallory', image.info['Description'])
        page = self.get(self.url + '/deed').get_data(as_text=True)
        self.assertIn(self.url + '/deed-full.webp', page)
        self.assertIn(self.url + '/deed.png?download=1', page)
        self.assertIn('Gruk will find them', page)
        self.assertNotIn('Retrieval pending', page)
        self.assertEqual(self.core.snapshot(), before)

    def test_cached_formats_require_current_ownership_and_remain_inline(self):
        award = self.win()
        for suffix, variant in [('deed.webp', 'preview'), ('deed-full.webp', 'display')]:
            response = self.get(self.url+'/'+suffix+'?download=1&name=Mallory')
            self.assertEqual(response.status_code, 200)
            self.assertNotIn('attachment', response.headers.get('Content-Disposition', ''))
            self.assertEqual(response.data, deeds.render_deed(award, variant=variant))
        self.get(self.url+'/deed.png')
        for actor, status in [(self.bob, 404), ({}, 401)]:
            for suffix in ('deed', 'deed.png', 'deed.webp', 'deed-full.webp'):
                with patch('gruk.routes.auction_live.render_deed') as render:
                    self.assertEqual(self.get(self.url+'/'+suffix, actor).status_code, status)
                    render.assert_not_called()

    def test_render_failure_and_busy_slots_preserve_saved_award(self):
        self.win()
        before = self.core.snapshot()
        with patch('gruk.routes.auction_live.render_deed', side_effect=OSError('fixture failure')):
            with self.assertLogs(app.logger, level='ERROR'):
                self.assertEqual(self.get(self.url+'/deed.png').status_code, 503)
        deeds.RENDER_SLOTS.acquire()
        deeds.RENDER_SLOTS.acquire()
        try:
            for suffix in ('deed.png', 'deed.webp', 'deed-full.webp'):
                response = self.get(self.url+'/'+suffix)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.headers['Retry-After'], '2')
        finally:
            deeds.RENDER_SLOTS.release()
            deeds.RENDER_SLOTS.release()
        self.assertEqual(self.core.snapshot(), before)
        self.assertEqual(self.get(self.url+'/deed.png').status_code, 200)

    def test_sample_requires_admin_and_creates_no_award(self):
        before = self.core.snapshot()
        for suffix in ('', '.png', '.webp'):
            path = '/auction/live/deeds/sample'+suffix
            self.assertEqual(self.get(path).status_code, 403)
            self.assertEqual(self.get(path, self.admin).status_code, 200)
        self.assertIn('Sample details only', self.get('/auction/live/deeds/sample', self.admin).get_data(as_text=True))
        self.assertEqual(self.core.snapshot(), before)
