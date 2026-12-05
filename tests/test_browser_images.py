"""Browser copies must never silently diverge from the approved source art."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

from PIL import Image
from app import app

ROOT = Path(app.static_folder)


class BrowserImageTests(unittest.TestCase):
    def test_shipped_copies_match_sources_and_keep_dimensions_and_alpha(self):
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
                    self.assertEqual(a.size, b.size)
                    self.assertEqual(a.info.get('icc_profile', b''), b.info.get('icc_profile', b''))
                    self.assertEqual(list(a.size), entry['size'])
                    self.assertEqual(a.convert('RGBA').getchannel('A').tobytes(),
                                     b.convert('RGBA').getchannel('A').tobytes())

    def test_auction_background_is_full_resolution_and_pixel_identical(self):
        manifest = json.loads((ROOT / 'browser-images.json').read_text(encoding='utf-8'))
        source = 'images/auction/backgrounds/auction-room.png'
        entry = manifest[source]
        self.assertTrue(entry['lossless'])
        with Image.open(ROOT / source) as a, Image.open(ROOT / entry['file']) as b:
            self.assertEqual(a.size, (1672, 941))
            self.assertEqual(a.convert('RGBA').tobytes(), b.convert('RGBA').tobytes())
