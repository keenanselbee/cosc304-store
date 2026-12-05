"""Manual finale reuses SQL bidding, immutable awards and the ordinary scheduler."""
from concurrent.futures import ThreadPoolExecutor

from auction_sql_fixture import SqlAuctionCase
from gruk.auction import sql_backend as backend


class FinaleTests(SqlAuctionCase):
    def queue(self):
        return backend.perform_action(self.admin, self.payload('queue_finale'))

    def test_only_admin_can_queue_and_cancel_with_receipt_retries(self):
        self.assert_error('forbidden', backend.perform_action, self.alice, self.payload('queue_finale'))
        request = self.payload('queue_finale')
        for _ in range(2):
            self.assertTrue(backend.perform_action(self.admin, request)['state']['admin']['finale_queued'])
        backend.perform_action(self.admin, self.payload('cancel_finale'))
        self.assertFalse(backend.get_room_state(self.admin)['admin']['finale_queued'])
        # Retrying a completed queue receipt cannot re-arm the cancelled finale.
        self.assertFalse(backend.perform_action(self.admin, request)['state']['admin']['finale_queued'])

    def test_early_finale_keeps_saved_prism_name_and_restarts_only_after_fresh_entry(self):
        self.queue()
        round_id = self.open_round()
        state = backend.get_room_state(self.admin)
        self.assertEqual(state['round']['item']['slug'], 'astral-prism')
        self.assertEqual(state['round']['item']['npc_interest'], 'high')
        self.assertFalse(state['admin']['finale_queued'])
        self.assert_error('round_busy', backend.perform_action, self.admin, self.payload('queue_finale'))
        self.bid(self.alice, 5, round_id)
        self.close_bidding()
        backend.tick()
        result = backend.get_room_state(self.alice)['result']
        self.assertEqual(result['finale_ends_at'] - result['post_sale_at'], 15000)
        self.assertEqual(result['item']['name'], 'Astral Prism')
        self.assertEqual(result['item']['deed']['title'], 'Astral Prism')
        self.assertEqual(result['charge'], 5)
        for _ in range(2):
            self.assertEqual(backend.settle_round(round_id, 'retry-final'), result)
        self.assertEqual(len(backend.get_winnings(self.alice)), 1)
        old_generation = backend.get_room_state(self.alice)['generation']
        self.finish_result()
        backend.tick()
        stopped = backend.get_room_state(self.alice)
        self.assertEqual(stopped['phase'], 'waiting')
        self.assertFalse(stopped['paused'])
        self.assertIsNone(stopped['round'])
        self.assertEqual(stopped['generation'], old_generation + 1)
        self.assertEqual(stopped['completed_finale']['cue_id'], result['cue_id'])
        self.assertEqual(self.sql('SELECT * FROM auction_presence WHERE eventId=?', self.event), [])
        self.assert_error('finale_complete', backend.update_presence, self.alice,
                          dict(tab_id='stale-document', visible=True, generation=stopped['generation']), 'a' * 64)
        self.assert_error('finale_complete', backend.update_presence, self.bob,
                          dict(tab_id='background-tab', visible=True, generation=stopped['generation'], finale_seen='old-cue'), 'b' * 64)
        visit = backend.visit_state(self.alice)
        self.assertEqual(visit['finale_id'], result['cue_id'])
        backend.update_presence(self.alice, dict(tab_id='fresh-document', visible=True,
            generation=stopped['generation'], finale_seen=visit['finale_id']), 'a' * 64)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'gathering')
        self.expire_phase(); backend.tick()
        restarted = backend.get_room_state(self.alice)
        self.assertEqual(restarted['round']['item']['slug'], 'thundergrumble')
        self.assertEqual(restarted['completed_finale'], stopped['completed_finale'])
        self.assertEqual(restarted['me']['balance'], stopped['me']['balance'])
        self.assertEqual(len(backend.get_winnings(self.alice)), 1)
        self.expire_phase(); backend.tick()
        stale_bid = self.payload('bid', round_id=backend.get_room_state(self.alice)['round']['id'], amount=5)
        stale_bid['finale_seen'] = None
        self.assert_error('finale_complete', backend.place_bid, self.alice, stale_bid)
        backend.perform_action(self.admin, self.payload('reset_room'))
        self.assertEqual(backend.get_room_state(self.alice)['completed_finale'], stopped['completed_finale'])

    def test_unsold_finale_does_not_evacuate_or_charge(self):
        self.queue(); self.open_round(); self.close_bidding(); backend.tick()
        result = backend.get_room_state(self.alice)['result']
        self.assertEqual(result['outcome'], 'unsold')
        self.assertNotIn('finale_ends_at', result)
        self.assertEqual(result['charge'], 0)
        self.assertEqual(backend.get_winnings(self.alice), [])
        self.finish_result(); backend.tick()
        stopped = backend.get_room_state(self.alice)
        self.assertFalse(stopped['paused'])
        self.assertEqual(stopped['phase'], 'waiting')
        self.assertEqual(stopped['completed_finale']['cue_id'], result['cue_id'])

    def test_explicit_host_pause_survives_finale_and_fresh_admission(self):
        self.queue(); self.open_round(); self.close_bidding(); backend.tick()
        backend.perform_action(self.admin, self.payload('pause'))
        self.finish_result(); self.presence(self.alice); backend.tick()
        state = backend.get_room_state(self.alice)
        self.assertEqual(state['phase'], 'waiting')
        self.assertTrue(state['paused'])

    def test_finale_completion_rolls_back_as_one_transaction(self):
        from unittest.mock import patch
        self.queue(); self.open_round(); self.close_bidding(); backend.tick()
        self.expire_phase(); backend.tick()  # Unsold results.
        self.expire_phase()
        before = self.snapshot()
        finish = backend.finish_finale
        def interrupted(*args):
            finish(*args)
            raise RuntimeError('interrupted')
        with patch('gruk.auction.sql_backend.finish_finale', side_effect=interrupted):
            with self.assertRaises(RuntimeError):
                backend.tick()
        self.assertEqual(self.snapshot(), before)

    def test_finished_lineup_stops_instead_of_wrapping(self):
        self.sql('UPDATE auction_room SET lineupPosition=999 WHERE eventId=?', self.event)
        self.presence(self.alice); backend.tick()
        self.expire_phase(); backend.tick()
        state = backend.get_room_state(self.alice)
        self.assertTrue(state['paused'])
        self.assertIsNone(state['round'])

    def test_default_lineup_has_ten_items_with_prism_last_and_device_disabled(self):
        slugs = [row[0] for row in self.sql('''SELECT i.slug FROM auction_event_item q
            JOIN auction_item i ON i.itemId=q.itemId WHERE q.eventId=? AND q.isEnabled=1
            ORDER BY q.position''', self.event)]
        self.assertEqual(len(slugs), 10)
        self.assertEqual(slugs[-2:], ['wabbajack', 'astral-prism'])
        self.assertNotIn('big-friendly-greeting-device', slugs)
        self.open_round('astral-prism')
        self.assertEqual(backend.get_room_state(self.alice)['round']['item']['slug'], 'astral-prism')

    def test_queue_during_bidding_does_not_interrupt_or_replay_on_restart(self):
        round_id = self.open_round()
        self.bid(self.alice, 5, round_id)
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda _: self.queue(), range(2)))
        self.assertEqual(backend.get_room_state(self.alice)['round']['id'], round_id)
        self.close_bidding(); backend.tick(); self.finish_result()
        self.presence(self.alice); backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['round']['item']['slug'], 'astral-prism')
        self.assertFalse(backend.get_room_state(self.admin)['admin']['finale_queued'])
