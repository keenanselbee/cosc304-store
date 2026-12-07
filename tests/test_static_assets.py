from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import json
from flask import Flask, url_for
from gruk.static_assets import configure_static_assets


class StaticAssetTests(unittest.TestCase):
    def test_only_successful_public_assets_receive_shared_cache_headers(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'voice.mp3').write_bytes(b'0123456789')
            (root / 'manifest.json').write_text('{}')
            app = Flask(__name__, static_folder=directory, static_url_path='/static')
            app.config['PRODUCTION'] = True
            configure_static_assets(app)
            @app.get('/private')
            def private():
                return 'private', 200, {'Cache-Control': 'private, no-store'}
            with app.test_client() as client:
                for method in ('get', 'head'):
                    with getattr(client, method)('/static/voice.mp3') as response:
                        self.assertEqual(response.headers['Cache-Control'], 'public, max-age=300')
                        self.assertEqual(response.mimetype, 'audio/mpeg')
                with client.get('/static/voice.mp3', headers={'Range': 'bytes=0-3'}) as response:
                    self.assertEqual(response.status_code, 206)
                    self.assertEqual(response.data, b'0123')
                    self.assertEqual(response.headers['Cache-Control'], 'public, max-age=300')
                with client.get('/static/manifest.json') as response:
                    self.assertEqual(response.headers['Cache-Control'], 'no-cache')
                with client.get('/private') as response:
                    self.assertEqual(response.headers['Cache-Control'], 'private, no-store')
                with client.get('/static/missing.mp3') as response:
                    self.assertEqual(response.status_code, 404)
                    self.assertNotIn('public', response.headers.get('Cache-Control', ''))

    def test_browser_variant_keeps_original_url_accessible_and_unmapped_images_unchanged(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'picture.png').write_bytes(b'original')
            (root / 'picture.webp').write_bytes(b'browser copy')
            (root / 'browser-images.json').write_text(json.dumps({'picture.png': {'file': 'picture.webp'}}))
            app = Flask(__name__, static_folder=directory)
            configure_static_assets(app)
            with app.test_request_context('/'):
                browser = url_for('static', filename='picture.png')
                self.assertTrue(browser.endswith('/picture.webp'))
                self.assertTrue(url_for('static', filename='unmapped.png').endswith('/unmapped.png'))
                with app.test_client() as client:
                    with client.get(browser) as response:
                        self.assertEqual(response.mimetype, 'image/webp')
                        self.assertEqual(response.data, b'browser copy')
                    with client.get(browser.replace('.webp', '.png')) as response:
                        self.assertEqual(response.data, b'original')

    def test_new_content_changes_url_but_other_assets_keep_their_cache(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            css = root / 'shop.css'
            css.write_text('old CSS')
            (root / 'room.js').write_text('room JS')
            app = Flask(__name__, static_folder=directory)
            configure_static_assets(app)
            with app.test_request_context('/'):
                before = url_for('static', filename='shop.css')
                script = url_for('static', filename='room.js')
                self.assertIn('?v=', before)
                self.assertIn('?v=', script)
                self.assertNotIn('?v=', url_for('static', filename='picture.png'))
                self.assertNotIn('?v=', url_for('static', filename='../missing.css'))
                css.write_text('new, longer CSS')
                after = url_for('static', filename='shop.css')
                self.assertNotEqual(before, after)
                self.assertEqual(script, url_for('static', filename='room.js'))
                with app.test_client().get(after) as response:
                    self.assertEqual(response.data, b'new, longer CSS')

    def test_production_versions_are_stable_across_workers_and_change_with_build(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'room.js'
            path.write_text('first build')
            def build():
                app = Flask(__name__, static_folder=directory)
                app.config['PRODUCTION'] = True
                configure_static_assets(app)
                with app.test_request_context('/'):
                    return url_for('static', filename='room.js')
            first = build()
            self.assertEqual(first, build())
            path.write_text('second build')
            self.assertNotEqual(first, build())
