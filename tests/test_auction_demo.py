"""Demo order and timing are one-run overrides of saved SQL room settings."""
from unittest.mock import patch

from auction_sql_fixture import SqlAuctionCase
from gruk.auction import sql_backend as backend
from gruk.database.auction_catalogue import load_catalogue


class DemoTests(SqlAuctionCase):
    def settings(self, **changes):
        state = backend.get_room_state(self.admin)
        return backend.perform_action(self.admin, self.payload('settings',
            settings=changes, settings_revision=state['settings_revision']))['state']

    def test_default_off_permissions_and_saved_settings(self):
        self.assertFalse(backend.get_room_state(self.admin)['settings']['demo_mode'])
        state = self.settings(bid_seconds=23, bid_max_seconds=47, bid_extension_seconds=7)
        self.assert_error('forbidden', backend.perform_action, self.alice, self.payload('settings',
            settings={'demo_mode': True}, settings_revision=state['settings_revision']))
        before = state['settings']
        state = self.settings(demo_mode=True)
        self.assertEqual(state['settings'], dict(before, demo_mode=True))
        self.assertEqual([state['next_settings'][key] for key in
                          ('bid_seconds', 'bid_max_seconds', 'bid_extension_seconds')], [15, 30, 5])
        self.assertEqual(self.settings(demo_mode=False)['settings'], before)

    def advance(self):
        if backend.get_room_state(self.admin)['phase'] == 'introduction':
            self.expire_phase(); backend.tick()
        self.close_bidding(); backend.tick(); self.finish_result()
        self.presence(self.alice); backend.tick()
        return backend.get_room_state(self.admin)

    def test_enable_late_never_rewinds_and_off_keeps_progress(self):
        self.open_round('seven-wish-orbs')
        state = self.settings(demo_mode=True)
        self.assertFalse(state['demo_jump_pending'])
        self.assertEqual(self.advance()['round']['item']['slug'], 'necronomicon')
        self.settings(demo_mode=False)
        self.assertEqual(self.advance()['round']['item']['slug'], 'wabbajack')

    def test_cancel_early_demo_jump_continues_normal_order(self):
        self.open_round('affectionate-cube')
        self.settings(demo_mode=True)
        self.settings(demo_mode=False)
        self.assertEqual(self.advance()['round']['item']['slug'], 'unobtainium')

    def test_manual_earlier_choice_is_one_explicit_revisit(self):
        self.open_round('holy-grail'); self.settings(demo_mode=True)
        backend.perform_action(self.admin, self.payload('select_item', slug='thundergrumble'))
        self.assertEqual(self.advance()['round']['item']['slug'], 'thundergrumble')
        self.assertEqual(self.advance()['round']['item']['slug'], 'affectionate-cube')

    def test_demo_lineup_preview_and_disabled_items(self):
        self.settings(demo_mode=True)
        self.presence(self.alice); backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['upcoming_item']['slug'], 'ronni-the-witch')
        with backend.transaction() as (cursor, room, _):
            observed = []
            while item := backend.catalogue_item(cursor, room):
                observed.append(item['slug']); room['lineupPosition'] = item['position'] + 1
            self.assertEqual(observed, [i['slug'] for i in load_catalogue() if i.get('enabled', True)][4:])
        self.sql('''UPDATE q SET isEnabled=0 FROM auction_event_item q JOIN auction_item i ON i.itemId=q.itemId
            WHERE q.eventId=? AND i.slug='ronni-the-witch' ''', self.event)
        with backend.transaction() as (cursor, room, _):
            room['lineupPosition'] = 5
            self.assertEqual(backend.catalogue_item(cursor, room)['slug'], 'seven-wish-orbs')

    def test_actual_demo_round_deadlines_and_progression(self):
        self.settings(demo_mode=True)
        round_id = self.open_round('ronni-the-witch')
        state = backend.get_room_state(self.admin)
        self.assertEqual(state['round']['bid_deadline'] - state['round']['bid_started_at'], 15000)
        self.assertEqual(state['round']['hard_deadline'] - state['round']['bid_started_at'], 30000)
        self.bid(self.alice, 5, round_id)
        self.close_bidding(); backend.tick(); self.finish_result()
        self.presence(self.alice); backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['round']['item']['slug'], 'seven-wish-orbs')

    def test_enable_during_cube_finishes_current_round_then_starts_ronni(self):
        round_id = self.open_round('affectionate-cube')
        current = backend.get_room_state(self.alice)['round']
        state = self.settings(demo_mode=True)
        self.assertTrue(state['demo_jump_pending'])
        self.assertEqual(state['round']['settings'], current['settings'])
        self.assertEqual(state['round']['hard_deadline'], current['hard_deadline'])
        self.bid(self.alice, 5, round_id)
        self.close_bidding(); backend.tick(); self.finish_result()
        self.presence(self.alice); backend.tick()
        state = backend.get_room_state(self.alice)
        self.assertFalse(state['demo_jump_pending'])
        self.assertEqual(state['round']['item']['slug'], 'ronni-the-witch')
        self.assertEqual(state['round']['settings']['bid_max_seconds'], 30)
        self.assertEqual(len(backend.get_winnings(self.alice)), 1)

    def test_selected_item_uses_demo_position_and_queue_overrides(self):
        self.settings(demo_mode=True)
        backend.perform_action(self.admin, self.payload('pause'))
        backend.perform_action(self.admin, self.payload('select_item', slug='wabbajack'))
        self.presence(self.alice)
        backend.perform_action(self.admin, self.payload('resume'))
        self.assertEqual(backend.get_room_state(self.alice)['upcoming_item']['slug'], 'wabbajack')
        backend.perform_action(self.admin, self.payload('queue_finale'))
        self.assertEqual(backend.get_room_state(self.alice)['upcoming_item']['slug'], 'astral-prism')

    def test_enable_during_gathering_preserves_display_then_queues_ronni(self):
        self.presence(self.alice); backend.tick()
        before = backend.get_room_state(self.alice)
        self.assertEqual(before['upcoming_item']['slug'], 'thundergrumble')
        state = self.settings(demo_mode=True)
        self.assertEqual(state['upcoming_item'], before['upcoming_item'])
        self.assertEqual(state['deadline'], before['deadline'])
        self.assertTrue(state['demo_jump_pending'])
        # Repeated toggles cannot replace the already-displayed item or timing.
        self.settings(demo_mode=False); self.settings(demo_mode=True)
        self.expire_phase(); backend.tick()
        current = backend.get_room_state(self.alice)['round']
        self.assertEqual(current['item']['slug'], 'thundergrumble')
        self.assertEqual(current['settings']['bid_seconds'], before['settings']['bid_seconds'])
        self.expire_phase(); backend.tick()
        self.bid(self.alice, 5, current['id'])
        self.close_bidding(); backend.tick(); self.finish_result()
        self.presence(self.alice); backend.tick()
        next_round = backend.get_room_state(self.alice)['round']
        self.assertEqual(next_round['item']['slug'], 'ronni-the-witch')
        self.assertEqual(next_round['settings']['bid_max_seconds'], 30)

    def test_queued_finale_still_overrides_preserved_demo_preview(self):
        self.presence(self.alice); backend.tick()
        self.settings(demo_mode=True)
        backend.perform_action(self.admin, self.payload('queue_finale'))
        self.assertEqual(backend.get_room_state(self.alice)['upcoming_item']['slug'], 'astral-prism')
        self.expire_phase(); backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['round']['item']['slug'], 'astral-prism')

    def test_demo_uses_displayed_queued_item_not_previous_cursor(self):
        self.sql('UPDATE auction_room SET lineupPosition=8 WHERE eventId=?', self.event)
        backend.perform_action(self.admin, self.payload('select_item', slug='thundergrumble'))
        self.presence(self.alice); backend.tick()
        state = self.settings(demo_mode=True)
        self.assertEqual(state['upcoming_item']['slug'], 'thundergrumble')
        self.assertTrue(state['demo_jump_pending'])
        self.expire_phase(); backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['round']['item']['slug'], 'thundergrumble')
        self.assertEqual(self.advance()['round']['item']['slug'], 'ronni-the-witch')

    def test_new_explicit_choice_overrides_gathering_demo_jump(self):
        self.presence(self.alice); backend.tick()
        self.settings(demo_mode=True)
        backend.perform_action(self.admin, self.payload('select_item', slug='affectionate-cube'))
        self.assertFalse(backend.get_room_state(self.alice)['demo_jump_pending'])
        self.expire_phase(); backend.tick()
        self.assertEqual(self.advance()['round']['item']['slug'], 'unobtainium')

    def test_enable_during_prism_still_ends_and_clears_pending_restart(self):
        self.open_round('astral-prism')
        self.settings(demo_mode=True)
        self.close_bidding(); backend.tick()
        self.finish_result(); backend.tick()
        state = backend.get_room_state(self.admin)
        self.assertFalse(state['settings']['demo_mode'])
        self.assertFalse(state['demo_jump_pending'])

    def test_reset_clears_pending_demo_restart(self):
        self.open_round('affectionate-cube')
        self.settings(demo_mode=True)
        backend.perform_action(self.admin, self.payload('pause'))
        backend.perform_action(self.admin, self.payload('reset_room'))
        self.close_bidding(); backend.tick(); self.finish_result()
        state = backend.get_room_state(self.admin)
        self.assertTrue(state['settings']['demo_mode'])
        self.assertFalse(state['demo_jump_pending'])

    def finish_demo(self, sold):
        normal = self.settings(bid_seconds=23, bid_max_seconds=47)['settings']
        self.settings(demo_mode=True)
        backend.perform_action(self.admin, self.payload('queue_finale'))
        round_id = self.open_round()
        if sold:
            self.bid(self.alice, 5, round_id)
        self.close_bidding(); backend.tick()
        self.finish_result(); backend.tick()
        ended = backend.get_room_state(self.alice)
        self.assertEqual(ended['settings'], normal)
        self.assertFalse(ended['demo_jump_pending'])
        self.assertEqual(ended['me']['balance'], 95 if sold else 100)
        self.assertEqual(len(backend.get_winnings(self.alice)), int(sold))
        self.presence(self.alice); backend.tick(); self.expire_phase(); backend.tick()
        restarted = backend.get_room_state(self.alice)
        self.assertEqual(restarted['round']['item']['slug'], 'thundergrumble')
        self.assertEqual(restarted['round']['settings']['bid_max_seconds'], 47)

    def test_sold_prism_restores_normal_settings_and_preserves_loot(self):
        self.finish_demo(True)

    def test_unsold_prism_also_restores_normal_settings(self):
        self.finish_demo(False)

    def test_auto_disable_rolls_back_with_finale_completion(self):
        self.settings(demo_mode=True)
        backend.perform_action(self.admin, self.payload('queue_finale'))
        self.open_round(); self.close_bidding(); backend.tick()
        self.expire_phase(); backend.tick(); self.expire_phase()
        before = self.snapshot()
        finish = backend.finish_finale
        def interrupted(*args):
            finish(*args)
            raise RuntimeError('interrupted')
        with patch.object(backend, 'finish_finale', side_effect=interrupted):
            with self.assertRaises(RuntimeError):
                backend.tick()
        self.assertEqual(self.snapshot(), before)
        self.assertTrue(backend.get_room_state(self.admin)['settings']['demo_mode'])
