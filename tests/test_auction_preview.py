"""The pre-round display follows the same SQL selection that creates the lot."""
from auction_sql_fixture import SqlAuctionCase
from gruk.auction import sql_backend as backend


class GatheringPreviewTests(SqlAuctionCase):
    def gathering(self):
        self.presence(self.alice)
        backend.tick()
        state = backend.get_room_state(self.alice)
        self.assertEqual(state['phase'], 'gathering')
        self.assertIsNone(state['round'])
        return state

    def test_default_preview_is_shared_read_only_and_not_a_round(self):
        state = self.gathering()
        before = self.snapshot()
        for actor in (self.alice, self.bob, self.admin):
            preview = backend.get_room_state(actor)['upcoming_item']
            self.assertEqual(preview['slug'], 'thundergrumble')
            self.assertEqual(set(preview), {'slug', 'name', 'kind'})
        self.assertEqual(self.snapshot(), before)
        self.assert_error('stale_round', backend.place_bid, self.alice,
                          self.payload('bid', round_id=1, amount=5))
        self.assertEqual(backend.get_room_state(self.alice)['deadline'], state['deadline'])

    def test_latest_selection_updates_preview_without_resetting_gathering(self):
        deadline = self.gathering()['deadline']
        backend.perform_action(self.admin, self.payload('queue_finale'))
        self.assertEqual(backend.get_room_state(self.bob)['upcoming_item']['slug'], 'astral-prism')
        self.assert_error('forbidden', backend.perform_action, self.alice,
                          self.payload('select_item', slug='affectionate-cube'))
        backend.perform_action(self.admin, self.payload('select_item', slug='affectionate-cube'))
        state = backend.get_room_state(self.admin)
        self.assertEqual(state['upcoming_item']['slug'], 'affectionate-cube')
        self.assertFalse(state['admin']['finale_queued'])
        self.assertEqual(state['deadline'], deadline)
        self.expire_phase()
        backend.tick()
        state = backend.get_room_state(self.alice)
        self.assertEqual(state['round']['item']['slug'], 'affectionate-cube')
        self.assertIsNone(state['upcoming_item'])
        queued = backend.perform_action(self.admin, self.payload('select_item', slug='thundergrumble'))['state']
        self.assertEqual(queued['round']['id'], state['round']['id'])
        self.assertEqual(queued['admin']['next_item']['slug'], 'thundergrumble')

    def test_cancel_prism_restores_selected_preview_and_queued_prism_starts(self):
        self.gathering()
        backend.perform_action(self.admin, self.payload('select_item', slug='affectionate-cube'))
        backend.perform_action(self.admin, self.payload('queue_finale'))
        backend.perform_action(self.admin, self.payload('cancel_finale'))
        self.assertEqual(backend.get_room_state(self.alice)['upcoming_item']['slug'], 'affectionate-cube')
        backend.perform_action(self.admin, self.payload('queue_finale'))
        self.expire_phase()
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['round']['item']['slug'], 'astral-prism')

    def test_waiting_and_results_never_substitute_the_default_preview(self):
        self.assertIsNone(backend.get_room_state(self.alice)['upcoming_item'])
        self.open_round('affectionate-cube')
        self.close_bidding()
        backend.tick()
        state = backend.get_room_state(self.alice)
        self.assertEqual(state['round']['item']['slug'], 'affectionate-cube')
        self.assertIsNone(state['upcoming_item'])
        backend.perform_action(self.admin, self.payload('queue_finale'))
        self.assertIsNone(backend.get_room_state(self.alice)['upcoming_item'])
