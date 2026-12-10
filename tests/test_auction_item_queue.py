"""Explicit item choices preserve the current round and displayed-item history."""
import json
from unittest.mock import patch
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
        self.assertEqual(advanced['previous_item_slug'], 'necronomicon')

    def gathering(self):
        self.presence(self.alice)
        backend.tick()
        state = backend.get_room_state(self.alice)
        self.assertEqual(state['phase'], 'gathering')
        self.assertEqual(state['upcoming_item']['slug'], 'thundergrumble')
        self.assertIsNone(state['previous_item_slug'])

    def test_immediate_prism_jump_remembers_unfinished_preview_and_survives_reads(self):
        self.gathering()
        request = self.payload('select_item', slug='astral-prism')
        jumped = backend.perform_action(self.admin, request)['state']
        self.assertIsNone(jumped['round'])
        self.assertEqual(jumped['upcoming_item']['slug'], 'astral-prism')
        self.assertEqual(jumped['previous_item_slug'], 'thundergrumble')
        before = self.snapshot()
        for actor in (self.alice, self.bob, self.admin):
            self.assertEqual(backend.get_room_state(actor)['previous_item_slug'], 'thundergrumble')
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(backend.perform_action(self.admin, request)['state']['previous_item_slug'], 'thundergrumble')
        self.expire_phase(); backend.tick()
        started = backend.get_room_state(self.alice)
        self.assertEqual(started['round']['item']['slug'], 'astral-prism')
        self.assertEqual(started['previous_item_slug'], 'thundergrumble')

    def test_preview_finale_cancellation_tracks_displays_and_reset_clears_history(self):
        self.gathering()
        self.queue('necronomicon')
        queued = backend.perform_action(self.admin, self.payload('queue_finale'))['state']
        self.assertEqual(queued['previous_item_slug'], 'necronomicon')
        cancelled = backend.perform_action(self.admin, self.payload('cancel_finale'))['state']
        self.assertEqual(cancelled['upcoming_item']['slug'], 'necronomicon')
        self.assertEqual(cancelled['previous_item_slug'], 'astral-prism')
        reset = backend.perform_action(self.admin, self.payload('reset_room'))['state']
        self.assertEqual(reset['upcoming_item']['slug'], 'thundergrumble')
        self.assertIsNone(reset['previous_item_slug'])

    def test_active_round_queue_backward_jump_and_repeat_follow_actual_history(self):
        self.open_round('necronomicon')
        self.assertIsNone(backend.get_room_state(self.alice)['previous_item_slug'])
        self.assertIsNone(self.queue('thundergrumble')['state']['previous_item_slug'])
        self.assertEqual(self.advance()['previous_item_slug'], 'necronomicon')
        queued = self.queue('thundergrumble')['state']
        self.assertEqual(queued['previous_item_slug'], 'necronomicon')
        repeated = self.advance()
        self.assertEqual(repeated['round']['item']['slug'], 'thundergrumble')
        self.assertEqual(repeated['previous_item_slug'], 'thundergrumble')

    def test_unstarted_round_replaced_while_paused_is_still_previous(self):
        self.gathering()
        self.expire_phase(); backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'introduction')
        backend.perform_action(self.admin, self.payload('pause'))
        self.queue('astral-prism')
        resumed = backend.perform_action(self.admin, self.payload('resume'))['state']
        self.assertEqual(resumed['upcoming_item']['slug'], 'astral-prism')
        self.assertEqual(resumed['previous_item_slug'], 'thundergrumble')

    def test_pre_tracking_room_records_current_preview_without_inventing_history(self):
        self.gathering()
        saved = json.loads(self.sql('SELECT presentationState FROM auction_room WHERE eventId=?', self.event)[0][0])
        saved.pop('lineup_current')
        self.sql('UPDATE auction_room SET presentationState=? WHERE eventId=?', json.dumps(saved), self.event)
        jumped = self.queue('astral-prism')['state']
        self.assertEqual(jumped['previous_item_slug'], 'thundergrumble')

    def test_unstarted_grail_sleep_wake_preserves_previous_for_returning_viewers(self):
        self.gathering()
        self.queue('holy-grail')
        self.expire_phase(); backend.tick()
        initial = backend.get_room_state(self.alice)
        self.assertEqual(initial['phase'], 'introduction')
        self.assertEqual(initial['previous_item_slug'], 'thundergrumble')
        self.empty_room(); self.expire_grace(); backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'sleeping')
        self.presence(self.alice); backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'waking')
        self.expire_phase(); backend.tick()
        for actor in (self.alice, self.bob, self.admin):
            resumed = backend.get_room_state(actor)
            self.assertEqual(resumed['phase'], 'introduction')
            self.assertNotEqual(resumed['round']['id'], initial['round']['id'])
            self.assertEqual(resumed['round']['item']['slug'], 'holy-grail')
            self.assertEqual(resumed['previous_item_slug'], 'thundergrumble')
        self.expire_phase(); backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['previous_item_slug'], 'thundergrumble')
        self.queue('holy-grail')
        self.assertEqual(self.advance()['previous_item_slug'], 'holy-grail')

    def test_unstarted_same_item_pause_resume_does_not_advance_history(self):
        self.gathering()
        self.queue('holy-grail')
        self.expire_phase(); backend.tick()
        backend.perform_action(self.admin, self.payload('pause'))
        backend.perform_action(self.admin, self.payload('resume'))
        self.expire_phase(); backend.tick()
        resumed = backend.get_room_state(self.alice)
        self.assertEqual(resumed['round']['item']['slug'], 'holy-grail')
        self.assertEqual(resumed['previous_item_slug'], 'thundergrumble')

    def test_failed_display_change_rolls_back_history_with_the_action(self):
        self.gathering()
        before = self.snapshot()
        original = backend.sql_presentation.remember_item

        def fail_after_history(state, slug, round_id=None):
            original(state, slug, round_id)
            if slug == 'astral-prism':
                raise RuntimeError('Injected display failure')

        with patch.object(backend.sql_presentation, 'remember_item', side_effect=fail_after_history):
            with self.assertRaisesRegex(RuntimeError, 'Injected display failure'):
                self.queue('astral-prism')
        self.assertEqual(self.snapshot(), before)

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
        self.assertEqual(self.advance()['round']['item']['slug'], 'astral-prism')

    def test_explicit_grail_queue_overrides_short_class_lineup(self):
        self.open_round('wabbajack'); self.mode(True)
        self.queue('holy-grail')
        self.assertEqual(self.advance()['round']['item']['slug'], 'holy-grail')
        self.assertEqual(self.advance()['round']['item']['slug'], 'astral-prism')

    def test_normal_wabbajack_still_continues_to_grail(self):
        self.open_round('wabbajack')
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
        self.sql('''UPDATE q SET isEnabled=0 FROM auction_event_item q JOIN auction_item i ON i.itemId=q.itemId
            WHERE q.eventId=? AND i.slug='holy-grail' ''', self.event)
        for slug in ['missing-item', 'holy-grail', "'; DROP TABLE auction_room;--"]:
            self.assert_error('invalid_item', self.queue, slug)
        self.assertEqual(backend.get_room_state(self.admin)['admin']['next_item']['slug'], 'necronomicon')

    def test_manual_bfg_sale_restarts_normal_lineup_without_resetting_ownership(self):
        self.open_round('holy-grail')
        self.mode(True)
        before = backend.get_room_state(self.admin)
        self.queue('big-friendly-greeting-device')
        self.assertEqual(backend.get_room_state(self.admin)['round'], before['round'])
        bfg = self.advance()
        self.assertEqual(bfg['round']['item']['slug'], 'big-friendly-greeting-device')
        self.assertTrue(bfg['settings']['demo_mode'])
        self.expire_phase(); backend.tick()
        self.bid(self.alice, 5, bfg['round']['id'])
        restarted = self.advance()
        self.assertEqual(restarted['round']['item']['slug'], 'thundergrumble')
        self.assertEqual(restarted['previous_item_slug'], 'big-friendly-greeting-device')
        self.assertFalse(restarted['settings']['demo_mode'])
        self.assertEqual(restarted['generation'], before['generation'])
        self.assertEqual(restarted['settings_revision'], before['settings_revision'] + 1)
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 295)
        self.assertEqual(backend.get_winnings(self.alice)[0]['item']['slug'], 'big-friendly-greeting-device')
        self.assertEqual(restarted['round']['settings']['bid_seconds'], before['settings']['bid_seconds'])

    def test_manual_bfg_unsold_restarts_and_explicit_queue_still_wins(self):
        self.gathering(); self.queue('big-friendly-greeting-device')
        self.expire_phase(); backend.tick(); self.expire_phase(); backend.tick()
        self.assertEqual(self.advance()['round']['item']['slug'], 'thundergrumble')
        self.queue('big-friendly-greeting-device'); self.advance()
        self.queue('holy-grail')
        self.assertEqual(self.advance()['round']['item']['slug'], 'holy-grail')
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 100)
        self.assertEqual(backend.get_winnings(self.alice), [])

    def test_manual_bfg_intro_survives_pause_and_sleep_without_becoming_automatic(self):
        self.gathering(); self.queue('big-friendly-greeting-device')
        self.expire_phase(); backend.tick()
        backend.perform_action(self.admin, self.payload('pause'))
        backend.perform_action(self.admin, self.payload('resume'))
        self.expire_phase(); backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['round']['item']['slug'], 'big-friendly-greeting-device')
        self.empty_room(); self.expire_grace(); backend.tick()
        self.presence(self.alice); backend.tick(); self.expire_phase(); backend.tick()
        resumed = backend.get_room_state(self.alice)
        self.assertEqual(resumed['round']['item']['slug'], 'big-friendly-greeting-device')
        self.assertEqual(resumed['previous_item_slug'], 'thundergrumble')
        with backend.transaction() as (cursor, room, _):
            room['lineupPosition'] = resumed['round']['item']['position']
            self.assertIsNone(backend.catalogue_item(cursor, room))

    def test_bfg_cannot_be_queued_after_prism_starts(self):
        self.open_round('astral-prism')
        before = self.snapshot()
        self.assert_error('round_busy', self.queue, 'big-friendly-greeting-device')
        self.assertEqual(self.snapshot(), before)

    def test_bfg_restart_failure_rolls_back_mode_and_position(self):
        self.gathering(); self.queue('big-friendly-greeting-device'); self.mode(True)
        self.expire_phase(); backend.tick(); self.expire_phase(); backend.tick()
        self.close_bidding(); backend.tick(); self.expire_phase(); backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'results')
        self.expire_phase()
        before = self.snapshot()
        with patch.object(backend.sql_presentation, 'save_room', side_effect=RuntimeError('restart failure')):
            with self.assertRaisesRegex(RuntimeError, 'restart failure'):
                backend.tick()
        self.assertEqual(self.snapshot(), before)
        backend.tick()
        restarted = backend.get_room_state(self.alice)
        self.assertEqual(restarted['lineup_position'], 1)
        self.assertFalse(restarted['settings']['demo_mode'])
