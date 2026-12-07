"""Explicit item choices preserve the current round and jump within active order."""
from auction_sql_fixture import SqlAuctionCase
from gruk.auction import sql_backend as backend


class ItemQueueTests(SqlAuctionCase):
    def test_public_lineup_cursor_tracks_actual_round_and_queue_without_admin_data(self):
        self.open_round('necronomicon')
        state = backend.get_room_state(self.alice)
        self.assertEqual(state['lineup_position'], state['round']['item']['position'])
        self.assertNotIn('admin', state)
        self.queue('holy-grail')
        queued = backend.get_room_state(self.alice)
        self.assertEqual(queued['lineup_position'], state['lineup_position'])
        self.assertEqual(queued['next_item_slug'], 'holy-grail')
        advanced = self.advance()
        self.assertEqual(advanced['lineup_position'], advanced['round']['item']['position'])
        self.assertEqual(advanced['round']['item']['slug'], 'holy-grail')

    def queue(self, slug):
        return backend.perform_action(self.admin, self.payload('select_item', slug=slug))

    def mode(self, enabled):
        state = backend.get_room_state(self.admin)
        backend.perform_action(self.admin, self.payload('settings',
            settings={'demo_mode': enabled}, settings_revision=state['settings_revision']))

    def advance(self):
        if backend.get_room_state(self.admin)['phase'] == 'introduction':
            self.expire_phase(); backend.tick()
        self.close_bidding(); backend.tick(); self.finish_result()
        self.presence(self.alice); backend.tick()
        return backend.get_room_state(self.admin)

    def test_queue_preserves_bids_deadlines_and_settles_before_jumping(self):
        round_id = self.open_round()
        self.bid(self.alice, 5, round_id)
        before = backend.get_room_state(self.admin)['round']
        queued = self.queue('necronomicon')
        self.assertEqual(queued['status'], 'queued')
        self.assertEqual(queued['state']['round'], before)
        state = self.advance()
        self.assertEqual(state['round']['item']['slug'], 'necronomicon')
        self.assertIsNone(state['admin']['next_item'])
        self.assertEqual(len(backend.get_winnings(self.alice)), 1)
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 95)

    def test_latest_choice_wins_and_receipt_retry_does_not_rearm(self):
        self.open_round()
        request = self.payload('select_item', slug='ronni-the-witch')
        backend.perform_action(self.admin, request)
        self.queue('wabbajack')
        state = backend.perform_action(self.admin, request)['state']
        self.assertEqual(state['admin']['next_item']['slug'], 'wabbajack')
        self.assertEqual(self.advance()['round']['item']['slug'], 'wabbajack')
        self.assertIsNone(backend.perform_action(self.admin, request)['state']['admin']['next_item'])

    def test_demo_jump_continues_after_selected_item_not_ronni(self):
        self.open_round('affectionate-cube')
        self.mode(True)
        self.queue('necronomicon')
        self.assertEqual(self.advance()['round']['item']['slug'], 'necronomicon')
        self.assertEqual(self.advance()['round']['item']['slug'], 'wabbajack')

    def test_mode_change_after_queue_uses_new_order(self):
        self.open_round()
        self.queue('wabbajack'); self.mode(True)
        self.assertEqual(self.advance()['round']['item']['slug'], 'wabbajack')
        self.assertEqual(self.advance()['round']['item']['slug'], 'holy-grail')

    def test_normal_jump_continues_from_catalogue_position(self):
        self.open_round()
        self.queue('necronomicon')
        current = self.advance()['round']['item']
        with backend.transaction() as (cursor, room, _):
            room['lineupPosition'] = current['position'] + 1
            expected = backend.catalogue_item(cursor, room)['slug']
        self.assertEqual(self.advance()['round']['item']['slug'], expected)

    def test_finale_and_item_queue_replace_each_other(self):
        self.open_round()
        self.queue('necronomicon')
        state = backend.perform_action(self.admin, self.payload('queue_finale'))['state']
        self.assertEqual(state['admin']['next_item']['slug'], 'astral-prism')
        self.assertTrue(state['admin']['finale_queued'])
        state = backend.perform_action(self.admin, self.payload('cancel_finale'))['state']
        self.assertEqual(state['admin']['next_item']['slug'], 'necronomicon')
        self.assertFalse(state['admin']['finale_queued'])
        backend.perform_action(self.admin, self.payload('queue_finale'))
        state = self.queue('holy-grail')['state']
        self.assertFalse(state['admin']['finale_queued'])
        self.assertEqual(state['admin']['next_item']['slug'], 'holy-grail')

    def test_permissions_invalid_items_and_finale_are_guarded(self):
        self.open_round('astral-prism')
        self.assert_error('forbidden', backend.perform_action, self.alice,
                          self.payload('select_item', slug='necronomicon'))
        self.assert_error('round_busy', self.queue, 'necronomicon')
        self.assertFalse(backend.get_room_state(self.admin)['admin']['can_queue_item'])

    def test_reset_clears_queue(self):
        backend.perform_action(self.admin, self.payload('pause'))
        self.queue('necronomicon')
        backend.perform_action(self.admin, self.payload('reset_room'))
        self.assertIsNone(backend.get_room_state(self.admin)['admin']['next_item'])

    def test_invalid_or_disabled_item_does_not_replace_queue(self):
        self.open_round(); self.queue('necronomicon')
        for slug in ['missing-item', 'big-friendly-greeting-device', "'; DROP TABLE auction_room;--"]:
            self.assert_error('invalid_item', self.queue, slug)
        self.assertEqual(backend.get_room_state(self.admin)['admin']['next_item']['slug'], 'necronomicon')
