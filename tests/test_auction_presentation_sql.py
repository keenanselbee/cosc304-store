"""Shared SQL speech, result presentation and bounded cross-round effects."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import timedelta
import json
import os
import unittest
from unittest.mock import patch

from auction_sql_fixture import SqlFixture
from gruk.auction import sql_backend as backend
from gruk.auction.audio import reading_ms, unsold_reading_ms


class SqlPresentationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = SqlFixture(os.environ['DB_NAME'])
        self.addCleanup(self.fixture.close)
        self.core = self.fixture.core
        self.alice, self.bob, self.admin = self.core.actors
        self.sql, self.event = self.core.sql, self.core.event
        self.now = self.sql('SELECT SYSUTCDATETIME()')[0][0]
        transaction = backend.transaction

        @contextmanager
        def clocked(*args, **kwargs):
            with transaction(*args, **kwargs) as (cursor, room, _):
                yield cursor, room, self.now

        clock = patch.object(backend, 'transaction', clocked)
        clock.start()
        self.addCleanup(clock.stop)
        self.core.expire_phase = lambda: self.sql('UPDATE auction_room SET deadline=? WHERE eventId=?',
                                                  self.now - timedelta(seconds=1), self.event)
        def close_bidding():
            self.sql('UPDATE auction_round SET bidStartedAt=?,bidDeadline=? WHERE eventId=? AND isCurrent=1',
                     self.now - timedelta(seconds=30), self.now - timedelta(seconds=1), self.event)
            self.core.expire_phase()
        self.core.close_bidding = close_bidding
        self.settings(bid_seconds=60, bid_max_seconds=120, crowd_throws=True)

    def settings(self, **changes):
        state = backend.get_room_state(self.admin)
        backend.perform_action(self.admin, self.core.payload('settings', settings=changes,
                               settings_revision=state['settings_revision']))

    def state(self, actor=None):
        return backend.get_room_state(actor or self.alice)

    def room_data(self):
        return json.loads(self.sql('SELECT presentationState FROM auction_room WHERE eventId=?', self.event)[0][0])

    def speech_due(self):
        self.now = self.sql('SELECT dialogueNextAt FROM auction_round WHERE eventId=? AND isCurrent=1', self.event)[0][0]
        self.core.presence(self.alice)
        self.core.presence(self.bob)
        backend.tick()
        return self.state()['round']['dialogue']

    def speech_round(self, lines):
        round_id = self.core.open_round('necronomicon')
        item = self.state()['round']['item']
        item.update(lines=lines, introduction='A book.', sales_pitch='Read carefully.')
        self.sql('UPDATE auction_round SET itemSnapshot=?,dialogueState=NULL,dialogueNextAt=? WHERE roundId=?',
                 backend.encode(item), self.now + timedelta(seconds=6), round_id)
        return round_id

    def settle(self):
        self.core.close_bidding()
        backend.tick()
        return self.state()['result']

    def drain(self):
        self.core.finish_result()
        self.assertEqual(self.state()['phase'], 'waiting')

    def test_shared_reply_idle_bid_clock_and_read_only_polls(self):
        round_id = self.speech_round([dict(cue=cue, text=text) for cue, text in
            [('reply', 'A reply.'), ('idle', 'A waiting line.'), ('bid', 'A bid response.')]])
        self.core.bid(self.alice, 5, round_id)
        deadline = self.state()['round']['bid_deadline']
        heard = []
        for kind in ('reply', 'idle', 'bid'):
            cue = self.speech_due()
            heard.append(cue['id'])
            self.assertEqual(cue['kind'], kind)
            self.assertEqual(cue, self.state(self.bob)['round']['dialogue'])
            self.assertGreaterEqual(cue['ends_at'] - cue['starts_at'], reading_ms(cue['text']) + 1000)
            before = self.core.snapshot()
            for _ in range(5):
                self.state(self.bob)
            self.assertEqual(self.core.snapshot(), before)
            self.assertEqual(self.state()['round']['bid_deadline'], deadline)
            self.assertNotIn('idle_indices', self.state()['round'])
            self.assertNotIn('pools', self.state())
        self.assertEqual(len(set(heard)), 3)
        self.speech_due()
        self.assertEqual(self.state()['round']['dialogue']['id'], heard[-1])

    def test_unused_idle_rotation_survives_lineup_reset_without_repeat(self):
        lines = [dict(cue='idle', text=text) for text in ('First.', 'Second.', 'Third.')]
        heard = []
        for index in range(3):
            self.speech_round(lines)
            heard.append(self.speech_due()['text'])
            self.settle()
            self.drain()
            pools = self.room_data()['pools']
            backend.perform_action(self.admin, self.core.payload('reset_room'))
            self.assertEqual(self.room_data()['pools'], pools)
        self.assertEqual(set(heard), {'First.', 'Second.', 'Third.'})
        self.speech_round(lines)
        self.assertNotEqual(self.speech_due()['text'], heard[-1])

    def test_late_or_empty_speech_does_not_consume_line_or_extend_bidding(self):
        text = 'An optional long performance.'
        self.speech_round([dict(cue='idle', text=text)])
        due = self.sql('SELECT dialogueNextAt FROM auction_round WHERE eventId=? AND isCurrent=1', self.event)[0][0]
        self.sql('UPDATE auction_round SET bidDeadline=? WHERE eventId=? AND isCurrent=1', due + timedelta(seconds=6), self.event)
        self.sql('UPDATE auction_room SET deadline=? WHERE eventId=?', due + timedelta(seconds=6), self.event)
        with patch('gruk.auction.audio.voice_durations', return_value={text: 8500}):
            self.assertIsNone(self.speech_due())
        self.assertEqual(self.room_data()['pools']['necronomicon']['remaining'], [0])
        before = self.core.snapshot()
        self.state()
        self.assertEqual(self.core.snapshot(), before)
        self.sql('DELETE FROM auction_presence WHERE eventId=?', self.event)
        backend.tick()
        self.assertIsNone(self.state()['round']['dialogue'])
        self.assertEqual(self.room_data()['pools']['necronomicon']['remaining'], [0])

    def test_concurrent_speech_and_rollback_do_not_consume_two_turns(self):
        self.speech_round([dict(cue='idle', text='A single saved line.')])
        self.now += timedelta(seconds=6)
        before = self.core.snapshot()
        with self.fixture.fail_statement('UPDATE auction_round SET dialogueState=', after=True), self.assertRaises(RuntimeError):
            backend.tick()
        self.assertEqual(self.core.snapshot(), before)
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda _: backend.tick(), range(8)))
        cue = self.state()['round']['dialogue']
        self.assertTrue(cue['id'].endswith(':line:1'))
        self.assertEqual(self.room_data()['pools']['necronomicon']['remaining'], [])

    @patch('gruk.auction.crowd_throws.random', return_value=0)
    @patch('gruk.auction.crowd_throws.choices', return_value=[2])
    def test_saved_all_bidders_throws_clutter_and_award_survive_retries(self, *_):
        round_id = self.core.open_round()
        self.core.presence(self.admin)
        self.core.bid(self.alice, 5, round_id)
        for index in range(12):
            self.core.bid(self.bob if index % 2 == 0 else self.admin, (index + 2) * 5, round_id)
        self.assertNotIn(self.alice['id'], {bid['actor_id'] for bid in self.state()['bids']})
        self.core.close_bidding()
        before = self.core.snapshot()
        with self.fixture.fail_statement('INSERT INTO auction_award', after=True), self.assertRaises(RuntimeError):
            backend.tick()
        self.assertEqual(self.core.snapshot(), before)
        backend.tick()
        result = self.state()['result']
        self.assertEqual(set(result['bidder_ids']), {actor['id'] for actor in self.core.actors})
        self.assertEqual({throw['actor_id'] for throw in result['crowd_throws']}, {self.alice['id'], self.bob['id']})
        clutter = self.state()['stage_clutter']
        self.assertEqual(len(clutter), 2)
        self.assertEqual(self.state(self.bob)['result'], result)
        self.assertEqual(self.state(self.bob)['stage_clutter'], clutter)
        award = backend.get_winnings(self.admin)[0]
        self.assertEqual(award['crowd_throws'], result['crowd_throws'])
        for _ in range(3):
            backend.tick()
            self.assertEqual(backend.settle_round(round_id, 'same-settlement'), result)
        self.assertEqual(self.state()['stage_clutter'], clutter)
        self.drain()
        self.core.open_round()
        self.assertEqual(self.state()['stage_clutter'], clutter)
        self.settle()
        self.drain()
        self.core.open_round()
        self.assertEqual(self.state()['stage_clutter'], clutter)
        self.settle()
        self.drain()
        self.core.open_round()
        self.assertEqual(self.state()['stage_clutter'], [])

    def test_restricted_and_absent_losers_cannot_throw(self):
        for restricted in (False, True):
            round_id = self.core.open_round()
            self.core.bid(self.alice, 5, round_id)
            self.core.bid(self.bob, 10, round_id)
            if restricted:
                backend.perform_action(self.admin, self.core.payload('restrict', actor_id=self.alice['id'], restricted=True))
            else:
                self.core.presence(self.alice, visible=False)
            with patch('gruk.auction.crowd_throws.random', return_value=0):
                result = self.settle()
            self.assertEqual(result['crowd_throws'], [])
            self.drain()

    def test_ten_item_run_finishes_at_prism_with_complete_sale_effect_windows(self):
        slugs = [row[0] for row in self.sql('''SELECT i.slug FROM auction_event_item q JOIN auction_item i ON i.itemId=q.itemId
            WHERE q.eventId=? AND q.isEnabled=1 ORDER BY q.position''', self.event)]
        self.assertEqual(len(slugs), 10)
        self.assertEqual(slugs[-1], 'astral-prism')
        seed = self.state()['appearance_seed']
        self.core.open_round(slugs[0])
        for slug in slugs:
            with self.subTest(item=slug):
                state = self.state()
                self.assertEqual(state['round']['item']['slug'], slug)
                self.core.presence(self.alice)
                self.core.bid(self.alice, 5, state['round']['id'])
                result = self.settle()
                window = self.state()['deadline'] - result['post_sale_at']
                closing = next((line['text'] for line in result['item']['lines'] if line['cue'] == 'sold'), 'Sold. Good purchase. No refunds.')
                minimum = {'astral-prism': 15000, 'seven-wish-orbs': 15000, 'wabbajack': 8000, 'unobtainium': 7500}.get(slug, reading_ms(closing))
                self.assertGreaterEqual(window, minimum)
                self.assertEqual(result['outcome'], 'vanished' if slug == 'unobtainium' else 'sold')
                self.assertEqual(result['charge'], 0 if slug == 'unobtainium' else 5)
                self.assertEqual(self.state()['appearance_seed'], seed)
                self.drain()
                backend.tick()
                if slug != 'astral-prism':
                    self.core.expire_phase()
                    backend.tick()
        self.assertFalse(self.state()['paused'])
        self.assertIsNotNone(self.state()['completed_finale'])
        self.assertIsNone(self.state()['round'])
        winnings = backend.get_winnings(self.alice)
        self.assertEqual(sum(row['outcome'] == 'sold' for row in winnings), 9)
        self.assertEqual(sum(row['outcome'] == 'vanished' for row in winnings), 1)
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_award WHERE eventId=?', self.event), [(9,)])
        self.assertEqual(self.state()['me']['balance'], 55)

    def test_unsold_items_reserve_full_comment_without_charge_or_award(self):
        # The separate manual-finale tests cover its unsold path through queue_finale.
        slugs = [row[0] for row in self.sql('''SELECT i.slug FROM auction_event_item q
            JOIN auction_item i ON i.itemId=q.itemId WHERE q.eventId=? AND q.isEnabled=1
            AND i.slug<>'astral-prism' ORDER BY q.position''', self.event)]
        for slug in slugs:
            with self.subTest(item=slug):
                self.core.open_round(slug)
                self.assertEqual(self.state()['round']['item']['slug'], slug)
                result = self.settle()
                self.assertEqual((result['outcome'], result['charge'], result['post_sale_at']), ('unsold', 0, None))
                if result['item'].get('unsold_comment'):
                    self.assertGreaterEqual(self.state()['deadline'] - result['unsold_comment_at'], unsold_reading_ms(result['item']['unsold_comment']))
                self.drain()
        self.assertEqual(backend.get_winnings(self.alice), [])
        self.assertEqual(self.state()['me']['balance'], 100)

    def test_juice_fades_over_four_new_rounds_reset_preserves_appearance(self):
        round_id = self.core.open_round('seven-wish-orbs')
        self.core.bid(self.alice, 5, round_id)
        self.settle()
        self.assertEqual(self.state()['juice'], dict(available=True, level=0))
        seed = self.state()['appearance_seed']
        self.drain()
        for level in (1, 2, 3, 0):
            self.core.open_round()
            self.assertEqual(self.state()['juice'], dict(available=bool(level), level=level))
            self.settle()
            self.drain()
        backend.perform_action(self.admin, self.core.payload('reset_room'))
        self.assertEqual(self.state()['appearance_seed'], seed)
        self.assertEqual(self.state()['juice'], dict(available=False, level=0))
        self.assertEqual(self.state()['stage_clutter'], [])

    def test_json_size_and_validity_are_bounded_in_sql(self):
        self.core.open_round()
        for table, column, invalid in (
                ('auction_room', 'presentationState', '{invalid'),
                ('auction_room', 'presentationState', json.dumps({'large': 'x' * 65536})),
                ('auction_round', 'dialogueState', json.dumps({'large': 'x' * 16384}))):
            with self.subTest(column=column), self.assertRaises(Exception):
                self.sql(f'UPDATE {table} SET {column}=? WHERE eventId=?', invalid, self.event)

    def test_npc_orb_win_creates_shared_juice_without_customer_charge_or_loot(self):
        self.settings(difficulty='hard', crowd_scaling=False)
        self.core.open_round('seven-wish-orbs')
        self.now = self.sql('SELECT nextAt FROM auction_npc_round WHERE eventId=?', self.event)[0][0]
        with patch('gruk.auction.npc_policy.accepts_offer', return_value=True):
            backend.tick()
        self.assertTrue(self.state()['round']['leader']['id'].startswith('npc:'))
        result = self.settle()
        self.assertEqual(result['outcome'], 'sold')
        self.assertEqual(self.state()['juice'], dict(available=True, level=0))
        self.assertEqual(self.state(self.bob)['juice'], self.state()['juice'])
        self.assertEqual(self.state()['me']['balance'], 100)
        self.assertEqual(backend.get_winnings(self.alice), [])
