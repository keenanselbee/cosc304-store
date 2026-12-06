"""Browser copies must never silently diverge from the approved source art."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

from PIL import Image
from app import app

ROOT = Path(app.static_folder)


class BrowserImageTests(unittest.TestCase):
    def test_aftermath_stock_matches_catalogue_and_ships_transparent_browser_art(self):
        from gruk.database.seed import CATALOGUE
        from gruk.database.shop_catalogue import SELLABLE_CATEGORIES
        from gruk.shop_aftermath import AFTERMATH_STOCK
        expected = {row[0]: (row[1], row[3], row[5]) for row in CATALOGUE if row[3] in SELLABLE_CATEGORIES}
        actual = {item['id']: (item['name'], item['category'], item['image']) for item in AFTERMATH_STOCK}
        self.assertEqual(actual, expected)
        for item in AFTERMATH_STOCK:
            with self.subTest(item=item['id']), Image.open(ROOT / 'images/products/aftermath' / (item['image'] + '.webp')) as image:
                self.assertEqual(image.size, (768, 768))
                self.assertEqual(image.mode, 'RGBA')
                self.assertEqual(image.getchannel('A').getextrema(), (0, 255))

    def test_shipped_copies_match_sources_and_keep_registered_alpha(self):
        manifest = json.loads((ROOT / 'browser-images.json').read_text(encoding='utf-8'))
        self.assertTrue(manifest)
        for source, entry in manifest.items():
            with self.subTest(source=source):
                original, variant = ROOT / source, ROOT / entry['file']
                self.assertNotIn('/deeds/', source)
                self.assertEqual(sha256(original.read_bytes()).hexdigest(), entry['source_sha256'])
                self.assertEqual(sha256(variant.read_bytes()).hexdigest(), entry['sha256'])
                self.assertLess(variant.stat().st_size, original.stat().st_size)
                with Image.open(original) as a, Image.open(variant) as b:
                    self.assertEqual(a.info.get('icc_profile', b''), b.info.get('icc_profile', b''))
                    self.assertEqual(list(b.size), entry['size'])
                    expected = a.convert('RGBA')
                    maximum = (512 if source.startswith('images/products/') and source.endswith('-gruk.png') else
                               896 if source.startswith('images/products/') else
                               768 if source.startswith('images/auction/items/ronni-talking-doll') else
                               384 if source.startswith('images/auction/items/gruk-orange-juice') else
                               1024 if source in {f'images/auction/items/{name}.png' for name in
                                                  ('lightning-orb-sheet', 'wabbajack-magic', 'wabbajack-blast', 'necronomicon-smoke')} else
                               768 if '/characters/' in source or '/lanterns/' in source else
                               512 if '/auction/gruk/' in source else
                               256 if '/reactions/' in source or source == 'images/elf-ear-bloody.png' else None)
                    if maximum:
                        expected.thumbnail((maximum, maximum), Image.Resampling.LANCZOS)
                    self.assertEqual(expected.size, b.size)
                    self.assertEqual(expected.getchannel('A').tobytes(),
                                     b.convert('RGBA').getchannel('A').tobytes())

    def test_dark_characters_match_lit_registration_and_alpha(self):
        files = list((ROOT / 'images/auction/characters/stylized/dark').glob('*.webp'))
        files += list((ROOT / 'images/auction/gruk/dark').glob('*.webp'))
        self.assertEqual(len(files), 45)
        for dark in files:
            with self.subTest(file=dark.name), Image.open(dark) as a, Image.open(dark.parent.parent / dark.name) as b:
                self.assertEqual(a.size, b.size)
                self.assertEqual(a.convert('RGBA').getchannel('A').tobytes(), b.convert('RGBA').getchannel('A').tobytes())

    def test_auction_background_is_full_resolution_and_pixel_identical(self):
        manifest = json.loads((ROOT / 'browser-images.json').read_text(encoding='utf-8'))
        source = 'images/auction/backgrounds/auction-room.png'
        entry = manifest[source]
        self.assertTrue(entry['lossless'])
        with Image.open(ROOT / source) as a, Image.open(ROOT / entry['file']) as b:
            self.assertEqual(a.size, (1672, 941))
            self.assertEqual(a.convert('RGBA').tobytes(), b.convert('RGBA').tobytes())
