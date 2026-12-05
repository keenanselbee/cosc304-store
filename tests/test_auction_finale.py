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

    def test_manual_only_round_keeps_saved_prism_name_and_resumes_lineup(self):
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
        self.finish_result()
        self.presence(self.alice)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['round']['item']['slug'], 'thundergrumble')

    def test_unsold_finale_does_not_evacuate_or_charge(self):
        self.queue(); self.open_round(); self.close_bidding(); backend.tick()
        result = backend.get_room_state(self.alice)['result']
        self.assertEqual(result['outcome'], 'unsold')
        self.assertNotIn('finale_ends_at', result)
        self.assertEqual(result['charge'], 0)
        self.assertEqual(backend.get_winnings(self.alice), [])

    def test_automatic_round_never_selects_prism_even_if_enabled(self):
        self.sql("UPDATE auction_event_item SET isEnabled=1 WHERE eventId=?", self.event)
        self.sql('UPDATE auction_room SET lineupPosition=999 WHERE eventId=?', self.event)
        self.presence(self.alice); backend.tick()
        self.expire_phase(); backend.tick()
        self.assertNotEqual(backend.get_room_state(self.alice)['round']['item']['slug'], 'astral-prism')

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
