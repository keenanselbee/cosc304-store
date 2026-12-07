"""Derived browser audio stays complete and in sync with its editing sources."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / 'static'


class BrowserAudioTests(unittest.TestCase):
    def test_exports_match_sources_and_manifest_timing(self):
        exports = json.loads((ROOT / 'browser-audio.json').read_text(encoding='utf-8'))
        self.assertEqual(set(exports), {p.relative_to(ROOT).as_posix() for p in (ROOT / 'audio').rglob('*.wav')})
        for source, entry in exports.items():
            with self.subTest(source=source):
                self.assertEqual(hashlib.sha256((ROOT / source).read_bytes()).hexdigest(), entry['source_sha256'])
                self.assertEqual(hashlib.sha256((ROOT / entry['file']).read_bytes()).hexdigest(), entry['sha256'])
                self.assertLess(entry['bytes'], entry['source_bytes'])
                self.assertLessEqual(abs(entry['decoded_frames'] - entry['frames']) / entry['sample_rate'], .005)
        def convert(value):
            if isinstance(value, dict):
                return {key: convert(item) for key, item in value.items()}
            if isinstance(value, list):
                return [convert(item) for item in value]
            if isinstance(value, str) and value.startswith('/static/'):
                entry = exports.get(value.removeprefix('/static/'))
                if entry:
                    return '/static/' + entry['file']
            return value
        for folder in ('auction', 'shop'):
            authored = json.loads((ROOT / 'audio' / folder / 'manifest.json').read_text(encoding='utf-8'))
            browser = json.loads((ROOT / 'audio' / folder / 'browser-manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(browser, convert(authored))
