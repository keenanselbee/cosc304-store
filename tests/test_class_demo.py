"""Class actors use the real bid/settlement ledger, never customer accounts."""
from datetime import timedelta
import json

from auction_sql_fixture import SqlAuctionCase
from gruk.auction import class_crowd, sql_backend as backend, sql_presentation


class ClassDemoTests(SqlAuctionCase):
    def test_public_queue_is_idempotent_and_only_host_can_cancel(self):
        from concurrent.futures import ThreadPoolExecutor
        self.assertEqual(backend.demo_queue(), dict(status='ready', can_queue=True))
        with ThreadPoolExecutor(max_workers=8) as pool:
            replies = list(pool.map(lambda _: backend.demo_queue('queue'), range(16)))
        self.assertTrue(all(reply == dict(status='queued', can_queue=False) for reply in replies))
        self.assert_error('forbidden', backend.demo_queue, 'cancel')
        self.assert_error('forbidden', backend.demo_queue, 'cancel', self.alice)
        self.assertEqual(backend.demo_queue('cancel', self.admin), dict(status='ready', can_queue=True))
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 100)

    def test_public_queue_rechecks_presence_including_host_and_unfinished_round(self):
        for actor in (self.alice, self.admin):
            self.presence(actor)
            self.assertEqual(backend.demo_queue()['status'], 'busy')
            self.assert_error('round_busy', backend.demo_queue, 'queue')
            self.assert_error('round_busy', backend.perform_action, self.admin, self.payload('queue_class_demo'))
            self.presence(actor, visible=False)
        self.open_round()
        self.sql('DELETE FROM auction_presence WHERE eventId=?', self.event)
        self.assert_error('round_busy', backend.demo_queue, 'queue')

    def toggle(self, enabled):
        state = backend.get_room_state(self.admin)
        return backend.perform_action(self.admin, self.payload('settings',
            settings={'demo_mode': enabled}, settings_revision=state['settings_revision']))['state']

    def test_queue_is_admin_only_and_waits_for_customer(self):
        settings = backend.get_room_state(self.admin)
        backend.perform_action(self.admin, self.payload('settings', settings={'auto_start': False},
            settings_revision=settings['settings_revision']))
        payload = self.payload('queue_class_demo')
        self.assert_error('forbidden', backend.perform_action, self.alice, payload)
        backend.perform_action(self.admin, payload)
        backend.perform_action(self.admin, payload)  # Receipt retry.
        self.presence(self.admin); backend.tick()
        state = backend.get_room_state(self.admin)
        self.assertTrue(state['class_demo_queued'])
        self.assertEqual(state['phase'], 'waiting')
        self.assertFalse(state['settings']['demo_mode'])
        self.presence(self.admin, visible=False)
        self.presence(self.alice); backend.tick()
        state = backend.get_room_state(self.alice)
        self.assertFalse(state['class_demo_queued'])
        self.assertTrue(state['settings']['demo_mode'])
        self.assertFalse(state['settings']['auto_start'], 'The normal saved setting stays intact')
        self.assertEqual(state['upcoming_item']['slug'], 'thundergrumble')
        self.assertEqual(state['me']['balance'], 300)
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_npc_participant WHERE eventId=?', self.event)[0][0], 49)
        self.assert_error('round_busy', backend.perform_action, self.admin, self.payload('queue_class_demo'))

    def test_cancel_leaves_normal_run_and_no_simulated_funds(self):
        backend.perform_action(self.admin, self.payload('queue_class_demo'))
        backend.perform_action(self.admin, self.payload('cancel_class_demo'))
        self.presence(self.alice); backend.tick()
        state = backend.get_room_state(self.alice)
        self.assertFalse(state['settings']['demo_mode'])
        self.assertFalse(state['class_demo_queued'])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_npc_participant WHERE eventId=?', self.event)[0][0], 7)

    def test_gradual_arrivals_budget_ranges_and_toggle_no_refill(self):
        self.toggle(True); self.presence(self.alice); backend.tick()
        with backend.transaction(True) as (cursor, room, now):
            self.assertEqual(sql_presentation.room_state(room)['class_crowd']['joined'], [])
            for quarter in range(1, 49):
                class_crowd.tick(cursor, room, None, {int(self.alice['id'].split(':')[1])}, now + timedelta(seconds=quarter / 4))
            joined = sql_presentation.room_state(room)['class_crowd']['joined']
            self.assertEqual(len(joined), 12)
            for npc, balance in cursor.execute('SELECT npcId,balance FROM auction_npc_participant WHERE eventId=? AND npcId>=8', self.event):
                low, high = class_crowd.TIERS[class_crowd.BY_ID[npc]['tier']]
                self.assertTrue(low <= balance <= high)
        self.sql('UPDATE auction_npc_participant SET balance=7 WHERE eventId=? AND npcId=8', self.event)
        self.toggle(False); self.toggle(True); backend.tick()
        self.assertEqual(self.sql('SELECT balance FROM auction_npc_participant WHERE eventId=? AND npcId=8', self.event)[0][0], 7)
        self.assertEqual(len([p for p in backend.get_room_state(self.alice)['roster'] if p['kind'] == 'demo' and p['present']]), 12)

    def test_affordable_bid_single_charge_and_real_customer_ownership(self):
        self.toggle(True); round_id = self.open_round()
        self.sql('UPDATE auction_npc_participant SET balance=0 WHERE eventId=? AND npcId>=8', self.event)
        self.sql('UPDATE auction_npc_participant SET balance=50 WHERE eventId=? AND npcId=8', self.event)
        with backend.transaction(True) as (cursor, room, now):
            state = sql_presentation.room_state(room)
            state['class_crowd'].update(joined=[8], arrived={'8': class_crowd.ms(now) - 5000}, next_join=class_crowd.ms(now) + 60000,
                                        next_bid=0)
            sql_presentation.save_room(cursor, room, state)
            for second in range(2, 10):
                lot = backend.current_round(cursor, room)
                class_crowd.tick(cursor, room, lot, {int(self.alice['id'].split(':')[1])}, now + timedelta(seconds=second))
            lot = backend.current_round(cursor, room)
            self.assertEqual(lot['leaderNpcId'], 8)
            self.assertTrue(5 <= lot['offer'] <= 50)
            amount = lot['offer']
        self.close_bidding(); backend.tick(); backend.tick()
        self.assertEqual(self.sql('SELECT balance FROM auction_npc_participant WHERE eventId=? AND npcId=8', self.event)[0][0], 50 - amount)
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 300)
        self.assertEqual(backend.get_winnings(self.alice), [])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_award WHERE roundId=?', round_id)[0][0], 1)

    def test_start_rolls_back_and_regular_npc_funding_excludes_classmates(self):
        before = self.snapshot()
        with self.assertRaises(RuntimeError):
            with backend.transaction(True) as (cursor, room, now):
                class_crowd.start(cursor, room, now)
                raise RuntimeError('interrupted')
        self.assertEqual(self.snapshot(), before)
        self.toggle(True); self.open_round()
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_npc_cap WHERE eventId=? AND npcId>=8', self.event)[0][0], 0)

    def test_human_reaction_grace_also_holds_with_ordinary_npcs_off(self):
        self.toggle(True)
        state = backend.get_room_state(self.admin)
        backend.perform_action(self.admin, self.payload('settings', settings={'difficulty':'off'},
            settings_revision=state['settings_revision']))
        round_id = self.open_round()
        self.bid(self.alice, 5, round_id)
        with backend.transaction(True) as (cursor, room, now):
            stamp = cursor.execute('SELECT acceptedAt FROM auction_bid WHERE roundId=?', round_id).fetchone()[0]
            presentation = sql_presentation.room_state(room)
            presentation['class_crowd']['next_bid'] = 0
            before = presentation['class_crowd']['attempts']
            sql_presentation.save_room(cursor, room, presentation)
            lot = backend.current_round(cursor, room)
            online = {int(self.alice['id'].split(':')[1])}
            class_crowd.tick(cursor, room, lot, online, stamp + timedelta(milliseconds=1499))
            self.assertEqual(sql_presentation.room_state(room)['class_crowd']['attempts'], before)
            class_crowd.tick(cursor, room, lot, online, stamp + timedelta(milliseconds=1500))
            self.assertEqual(sql_presentation.room_state(room)['class_crowd']['attempts'], before + 1)

    def test_room_target_respects_real_customers_and_empty_room_stops(self):
        self.toggle(True); self.open_round('wabbajack')
        with backend.transaction(True) as (cursor, room, now):
            lot = backend.current_round(cursor, room)
            # Check arrivals without submitting bids or advancing the auction clock.
            room['phase'] = 'introduction'
            cursor.execute('UPDATE auction_presence SET expiresAt=DATEADD(second,300,?) WHERE eventId=?', now, self.event)
            online = backend.present(cursor, self.event, now)
            for second in range(1, 100):
                class_crowd.tick(cursor, room, lot, online, now + timedelta(seconds=second))
            joined = sql_presentation.room_state(room)['class_crowd']['joined']
            self.assertEqual(len(joined), 41)  # Seven NPCs + two customers + 41 classmates.
            before = room['presentationState']
            self.assertFalse(class_crowd.tick(cursor, room, lot, set(), now + timedelta(seconds=200)))
            self.assertEqual(room['presentationState'], before)
