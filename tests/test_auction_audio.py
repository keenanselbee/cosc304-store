"""Authored sound assets and server timing share one catalogue, without SQL."""
import hashlib
import json
import struct
from pathlib import Path
import unittest
import wave
from unittest.mock import patch

from gruk.auction.audio import reading_ms, voice_durations
from gruk.database.auction_catalogue import load_catalogue

ROOT = Path(__file__).resolve().parents[1]


class AuctionAudioTests(unittest.TestCase):
    def test_annihilation_roar_remains_audible_through_final_expansion(self):
        with wave.open(str(ROOT / 'static/audio/auction/annihilation-storm.wav'), 'rb') as audio:
            self.assertEqual(audio.getnframes() / audio.getframerate(), 15)
            audio.setpos(14 * audio.getframerate())
            samples = struct.unpack('<' + 'h' * audio.getframerate() * audio.getnchannels(), audio.readframes(audio.getframerate()))
        self.assertGreater(sum(abs(value) for value in samples[:int(len(samples) * .9)]) / (len(samples) * .9), 500)
        self.assertLessEqual(max(abs(value) for value in samples[-2:]), 2)

    def test_missing_or_invalid_optional_catalogue_keeps_caption_timing(self):
        for failure in (FileNotFoundError(), ValueError('Invalid audio manifest')):
            voice_durations.cache_clear()
            try:
                with patch.object(Path, 'read_text', side_effect=failure):
                    self.assertEqual(reading_ms('Captions still work.'), 4000)
            finally:
                voice_durations.cache_clear()

    def test_every_current_line_has_a_valid_performance_with_matching_words_and_duration(self):
        manifest = json.loads((ROOT / 'static/audio/auction/manifest.json').read_text())
        self.assertEqual(len({line['id'] for line in manifest['lines']}), len(manifest['lines']))
        for item in load_catalogue():
            for text in [item['introduction'], item['sales_pitch'], item['unsold_comment'], *[line['text'] for line in item.get('lines', [])]]:
                matches = [line for line in manifest['lines'] if line['item_slug'] == item['slug'] and line['text'] == text]
                self.assertEqual(len(matches), 1, text)
        for line in manifest['lines']:
            with self.subTest(line=line['id']):
                self.assertTrue(line['url'].startswith('/static/audio/auction/'))
                with wave.open(str(ROOT / line['url'].lstrip('/')), 'rb') as audio:
                    self.assertEqual(audio.getframerate(), 24000)
                    self.assertEqual(audio.getsampwidth(), 2)
                    seconds = audio.getnframes() / audio.getframerate()
                    self.assertAlmostEqual(seconds, line['seconds'], places=4)
                self.assertGreaterEqual(reading_ms(line['text']), seconds * 1000 + 200)
                self.assertEqual(' '.join(word['word'] for word in line['words']), line['text'])
                self.assertTrue(all(0 <= word['at'] < seconds for word in line['words']))

    def test_preserved_and_generated_audio_matches_source_record(self):
        for filename in ('auction-voices-source.json', 'auction-notifications-source.json', 'shop-voice-source.json', 'auction-bids-source.json'):
            data = json.loads((ROOT / 'assets/audio' / filename).read_text())
            for asset in data['assets']:
                if 'sha256' in asset:
                    self.assertEqual(hashlib.sha256((ROOT / asset['file']).read_bytes()).hexdigest(), asset['sha256'], asset['file'])

    def test_long_approved_performances_extend_reading_budget_not_bidding(self):
        self.assertGreaterEqual(reading_ms('A thousand-year voyage beneath the stars... and somehow I am here.'), 6045)
        self.assertGreaterEqual(reading_ms('I was promised a summoning. This is a clearance sale.'), 5742)
        self.assertEqual(reading_ms(''), 0)
        self.assertEqual(reading_ms('Unvoiced fallback.'), 4000)

    def test_bid_voices_cover_host_and_both_presentations_of_every_creature(self):
        bank = json.loads((ROOT / 'static/audio/auction/manifest.json').read_text())['bidVoices']
        self.assertEqual(len(bank['clips']), 48)
        self.assertEqual(len({clip['id'] for clip in bank['clips']}), 48)
        for race in ('orc', 'ogre', 'goblin', 'troll', 'dragonborn', 'tiefling', 'elf'):
            for voice in ('masculine', 'feminine'):
                profiles = [p for p in bank['profiles'] if p['id'] != 'gruk' and not p.get('npc_only') and p['race'] == race and p['voice'] == voice]
                self.assertEqual(len(profiles), 1, (race, voice))
        self.assertTrue(any(p['id'] == 'gruk' for p in bank['profiles']))
        for profile in bank['profiles']:
            clips = [c for c in bank['clips'] if c['profile'] == profile['id']]
            self.assertEqual(len(clips), 3)
            for clip in clips:
                with wave.open(str(ROOT / clip['url'].lstrip('/')), 'rb') as audio:
                    self.assertEqual((audio.getnchannels(), audio.getsampwidth(), audio.getframerate()), (1, 2, 24000))
                    self.assertAlmostEqual(audio.getnframes() / 24000, clip['seconds'])
                    samples = struct.unpack('<' + 'h' * audio.getnframes(), audio.readframes(audio.getnframes()))
                    self.assertGreater(max(abs(x) for x in samples), 3000)
                    self.assertLessEqual(max(abs(x) for x in samples), 26870)
