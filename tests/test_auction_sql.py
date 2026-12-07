"""basic auction transactions on the test runner's disposable sql database"""
from concurrent.futures import ThreadPoolExecutor
import importlib
import secrets
import time
from unittest.mock import patch
from uuid import uuid4

from gruk.auction import sql_backend as backend
from gruk.auction.contracts import AuctionError
from gruk.database.connection import get_connection
from gruk.security.passwords import hash_password
from gruk.database.auction_catalogue import import_catalogue, load_catalogue
from auction_process import AuctionServer, HttpSession
from auction_sql_fixture import SqlAuctionCase


class SqlAuctionTests(SqlAuctionCase):
    def test_transaction_clock_is_read_after_waiting_for_room_lock(self):
        def read_clock():
            with backend.transaction(True) as (_, _, now):
                return now
        blocker = get_connection()
        try:
            blocker.execute('SELECT eventId FROM auction_room WITH (XLOCK,HOLDLOCK) WHERE eventId=?', self.event).fetchone()
            with ThreadPoolExecutor(max_workers=1) as workers:
                future = workers.submit(read_clock)
                try:
                    until = time.monotonic() + 3
                    while not blocker.execute('''SELECT COUNT(*) FROM sys.dm_exec_requests
                        WHERE database_id=DB_ID() AND session_id<>@@SPID AND wait_type LIKE 'LCK%' ''').fetchone()[0]:
                        self.assertLess(time.monotonic(), until, 'The transaction did not wait for the room lock')
                        time.sleep(.01)
                    self.assertFalse(future.done())
                    released = blocker.execute('SELECT SYSUTCDATETIME()').fetchone()[0]
                finally:
                    blocker.rollback()
                self.assertGreaterEqual(future.result(timeout=5), released)
        finally:
            blocker.close()

    def test_selected_race_is_shared_in_sql_roster_after_reconnect(self):
        self.sql('UPDATE customer SET characterRace=? WHERE customerId=?',
                 'dragonborn', int(self.alice['id'].split(':')[1]))
        self.presence(self.alice)
        for viewer in (self.alice, self.bob, self.admin):
            roster = backend.get_room_state(viewer)['roster']
            self.assertEqual(next(p for p in roster if p['id'] == self.alice['id'])['race'], 'dragonborn')
        self.presence(self.alice, visible=False)
        self.presence(self.alice, session='b' * 64)
        roster = backend.get_room_state(self.bob)['roster']
        self.assertEqual(next(p for p in roster if p['id'] == self.alice['id'])['race'], 'dragonborn')

    def test_customer_state_hides_other_balances_and_restrictions(self):
        self.presence(self.alice)
        self.presence(self.bob)
        bob_id = int(self.bob['id'].split(':')[1])
        self.sql('UPDATE auction_participant SET isEligible=0 WHERE eventId=? AND customerId=?', self.event, bob_id)
        before = self.snapshot()
        state = backend.get_room_state(dict(self.alice, is_admin=True))
        self.assertTrue(state['me']['eligible'])
        self.assertEqual(state['me']['balance'], 100)
        for row in state['roster']:
            self.assertNotIn('eligible', row)
            self.assertNotIn('balance', row)
        self.assertFalse(backend.get_room_state(self.bob)['me']['eligible'])
        host = backend.get_room_state(dict(self.admin, is_admin=False))
        bob = next(row for row in host['roster'] if row['id'] == self.bob['id'])
        self.assertEqual((bob['eligible'], bob['balance'], bob['present']), (False, 100, False))
        self.assertEqual(self.snapshot(), before)

    def test_unjoined_host_reads_and_controls_never_enroll_or_fund(self):
        host_id = int(self.admin['id'].split(':')[1])
        self.sql('DELETE FROM auction_participant WHERE eventId=? AND customerId=?', self.event, host_id)
        before = self.snapshot()
        for _ in range(2):
            state = backend.get_room_state(self.admin)
            self.assertEqual((state['phase'], state['me']['balance']), ('waiting', 0))
            self.assertEqual(backend.get_winnings(self.admin), [])
            self.assertEqual(backend.get_loot_notice(self.admin)['latest'], 0)
        self.assertEqual(self.snapshot(), before)
        backend.perform_action(self.admin, self.payload('pause'))
        self.assert_error('not_joined', self.presence, self.admin)
        self.assertEqual(self.sql('SELECT balance FROM auction_participant WHERE eventId=? AND customerId=?',
                                 self.event, host_id), [])

    def test_loot_notice_is_owned_and_event_scoped_without_losing_old_winnings(self):
        round_id = self.open_round()
        self.bid(self.alice, 5, round_id)
        self.close_bidding()
        backend.tick()
        before = self.snapshot()
        self.assertEqual(backend.get_loot_notice(self.alice),
                         dict(actor_id=self.alice['id'], scope=f'sql:{self.event}',
                              latest=backend.get_winnings(self.alice)[0]['award_id']))
        self.assertEqual(backend.get_loot_notice(self.bob)['latest'], 0)
        self.assertEqual(self.snapshot(), before)
        # Switch to the original event; historical ownership still belongs to Alice.
        self.sql('UPDATE auction_event SET isOpen=0 WHERE eventId=?', self.event)
        self.sql('UPDATE auction_event SET isOpen=1 WHERE eventId=?', self.original)
        self.assertEqual(backend.get_loot_notice(self.alice),
                         dict(actor_id=self.alice['id'], scope=f'sql:{self.original}', latest=0))
        self.assertEqual(backend.get_winnings(self.alice)[0]['round_id'], round_id)

    def test_retry_after_response_loss_keeps_original_bid_and_deadline(self):
        round_id = self.open_round()
        payload = self.payload('bid', round_id=round_id, amount=15)
        with patch.object(backend, 'get_room_state', side_effect=RuntimeError('response lost after commit')):
            with self.assertRaises(RuntimeError):
                backend.place_bid(self.alice, payload)
        before = self.snapshot()
        self.assertEqual(backend.place_bid(self.alice, payload)['status'], 'accepted')
        self.assertEqual(self.snapshot(), before)
        self.close_bidding()
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 85)
        self.assertEqual(len(backend.get_winnings(self.alice)), 1)

    def test_invalid_actor_bounds_and_restricted_presence(self):
        for identity in ('npc:1', 'customer:0', 'customer:2147483648', 'customer:9999999999'):
            self.assert_error('unauthenticated', backend.get_room_state, dict(id=identity))
        self.presence(self.alice)
        self.sql('UPDATE auction_participant SET isEligible=0 WHERE eventId=?', self.event)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'waiting')

    def test_two_host_sessions_share_one_host_and_one_departure_keeps_room_awake(self):
        before = backend.get_room_state(self.admin)['me']['balance']
        self.presence(self.admin, 'host-browser-one', session='a' * 64)
        self.presence(self.admin, 'host-browser-two', session='b' * 64)
        state = backend.get_room_state(self.admin)
        hosts = [person for person in state['roster'] if person['kind'] == 'admin']
        self.assertEqual(len(hosts), 1)
        self.assertTrue(hosts[0]['present'])
        self.assertEqual(state['me']['balance'], before)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.admin)['phase'], 'gathering')
        self.presence(self.admin, 'host-browser-one', visible=False, session='a' * 64)
        backend.tick()
        state = backend.get_room_state(self.admin)
        self.assertIsNone(state['empty_deadline'])
        self.assertTrue(next(person for person in state['roster'] if person['kind'] == 'admin')['present'])

    def test_concurrent_presence_caps_tabs_and_keeps_session_departures_isolated(self):
        def enter(index):
            try:
                backend.update_presence(self.alice, dict(tab_id=f'presence-tab-{index}', visible=True, generation=1), 'a' * 64)
                return 'accepted'
            except AuctionError as error:
                return error.code
        with ThreadPoolExecutor(max_workers=5) as workers:
            outcomes = list(workers.map(enter, range(5)))
        self.assertEqual(outcomes.count('accepted'), 4)
        self.assertEqual(outcomes.count('too_many_tabs'), 1)
        customer = int(self.alice['id'].split(':')[1])
        rows = self.sql('SELECT tabId,sessionHash,expiresAt FROM auction_presence WHERE eventId=? AND customerId=? ORDER BY tabId', self.event, customer)
        self.assertEqual(len(rows), 4)
        tab = rows[0][0]
        update = dict(tab_id=tab, visible=True, generation=1)
        backend.update_presence(self.alice, update, 'a' * 64)  # Refreshing one of four is allowed.
        self.assert_error('too_many_tabs', backend.update_presence, self.alice, update, 'b' * 64)
        backend.update_presence(self.alice, dict(update, visible=False), 'a' * 64)
        backend.update_presence(self.alice, update, 'b' * 64)
        backend.update_presence(self.alice, dict(update, visible=False), 'a' * 64)
        self.assertEqual(self.sql('SELECT sessionHash FROM auction_presence WHERE eventId=? AND customerId=? AND tabId=?',
                                 self.event, customer, tab), [('b' * 64,)])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_presence WHERE eventId=? AND customerId=?', self.event, customer), [(4,)])
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 100)

    def test_active_tab_renewal_can_share_room_read_lock_without_changing_revision(self):
        self.presence(self.alice)
        before = backend.get_room_state(self.alice)
        customer = int(self.alice['id'].split(':')[1])
        expiry = self.sql('SELECT expiresAt FROM auction_presence WHERE eventId=? AND customerId=?', self.event, customer)[0][0]
        with ThreadPoolExecutor(max_workers=1) as workers:
            with backend.transaction():
                future = workers.submit(backend.update_presence, self.alice,
                    dict(tab_id='test-tab-123', visible=True, generation=before['generation']), 'a' * 64)
                renewed = future.result(timeout=2)['state']
        self.assertEqual(renewed['revision'], before['revision'])
        self.assertEqual(renewed['me'], before['me'])
        self.assertGreater(self.sql('SELECT expiresAt FROM auction_presence WHERE eventId=? AND customerId=?', self.event, customer)[0][0], expiry)
        self.assert_error('stale_generation', backend.update_presence, self.alice,
            dict(tab_id='test-tab-123', visible=True, generation=0), 'a' * 64)
        self.sql('UPDATE customer SET isActive=0 WHERE customerId=?', customer)
        self.assert_error('unauthenticated', backend.update_presence, self.alice,
            dict(tab_id='test-tab-123', visible=True, generation=before['generation']), 'a' * 64)

    def test_expired_tab_rejoins_and_departure_still_changes_room_revision(self):
        self.presence(self.alice)
        before = backend.get_room_state(self.alice)['revision']
        self.sql('UPDATE auction_presence SET expiresAt=DATEADD(second,-1,SYSUTCDATETIME()) WHERE eventId=?', self.event)
        resumed = self.presence(self.alice)['state']
        self.assertGreater(resumed['revision'], before)
        departed = self.presence(self.alice, visible=False)['state']
        self.assertGreater(departed['revision'], resumed['revision'])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_presence WHERE eventId=?', self.event), [(0,)])

    def test_high_saved_seat_allocation_reuses_only_offline_seat_and_keeps_loot(self):
        lot = self.open_round()
        self.bid(self.alice, 5, lot)
        self.close_bidding()
        backend.tick()
        winnings = backend.get_winnings(self.alice)
        alice, newcomer = (int(a['id'].split(':')[1]) for a in (self.alice, self.admin))
        self.presence(self.alice, visible=False)
        self.sql('UPDATE auction_participant SET seat=206 WHERE eventId=? AND customerId=?', self.event, alice)
        self.sql('UPDATE customer SET isAdmin=0 WHERE customerId=?', newcomer)
        bob_seat = self.sql('SELECT seat FROM auction_participant WHERE eventId=? AND customerId=?',
                            self.event, int(self.bob['id'].split(':')[1]))
        before = self.sql('SELECT customerId,balance FROM auction_participant WHERE eventId=? ORDER BY customerId', self.event)
        self.presence(self.admin)
        self.assertEqual(self.sql('SELECT seat FROM auction_participant WHERE eventId=? AND customerId=?', self.event, alice), [(None,)])
        self.assertEqual(self.sql('SELECT seat FROM auction_participant WHERE eventId=? AND customerId=?', self.event, newcomer), [(206,)])
        self.assertEqual(self.sql('SELECT seat FROM auction_participant WHERE eventId=? AND customerId=?',
                                 self.event, int(self.bob['id'].split(':')[1])), bob_seat)
        self.assertEqual(self.sql('SELECT customerId,balance FROM auction_participant WHERE eventId=? ORDER BY customerId', self.event), before)
        self.assertEqual(backend.get_winnings(self.alice), winnings)

    def test_concurrent_arrivals_cannot_reclaim_the_same_offline_seat(self):
        alice, host = (int(a['id'].split(':')[1]) for a in (self.alice, self.admin))
        self.sql('UPDATE auction_participant SET seat=206 WHERE eventId=? AND customerId=?', self.event, alice)
        self.sql('UPDATE customer SET isAdmin=0 WHERE customerId=?', host)
        def arrive(actor):
            try:
                self.presence(actor)
                return 'accepted'
            except AuctionError as error:
                return error.code
        with ThreadPoolExecutor(max_workers=2) as workers:
            outcomes = list(workers.map(arrive, (self.bob, self.admin)))
        self.assertCountEqual(outcomes, ['accepted', 'accepted'])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_participant WHERE eventId=? AND seat=206', self.event), [(1,)])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_presence WHERE eventId=?', self.event), [(2,)])
        self.assertEqual(self.sql('SELECT seat FROM auction_participant WHERE eventId=? AND seat IS NOT NULL ORDER BY seat', self.event), [(7,), (206,)])

    def test_sparse_live_seats_admit_concurrent_arrivals_without_moving_existing_customer(self):
        alice, host = (int(a['id'].split(':')[1]) for a in (self.alice, self.admin))
        self.sql('UPDATE auction_participant SET seat=206 WHERE eventId=? AND customerId=?', self.event, alice)
        self.sql('UPDATE customer SET isAdmin=0 WHERE customerId=?', host)
        self.presence(self.alice)
        with ThreadPoolExecutor(max_workers=2) as workers:
            list(workers.map(self.presence, (self.bob, self.admin)))
        self.assertEqual(self.sql('SELECT seat FROM auction_participant WHERE eventId=? ORDER BY seat', self.event), [(7,), (8,), (206,)])
        self.assertEqual(self.sql('SELECT seat,balance FROM auction_participant WHERE eventId=? AND customerId=?', self.event, alice), [(206,100)])

    def test_actual_full_customer_capacity_rejects_extra_customer_but_allows_admin(self):
        for _ in range(198):
            self.extra_participant()
        self.sql('''WITH seats AS (SELECT p.seat,ROW_NUMBER() OVER (ORDER BY p.customerId)+6 AS allocated
            FROM auction_participant p JOIN customer c ON c.customerId=p.customerId
            WHERE p.eventId=? AND c.isAdmin=0)
            UPDATE seats SET seat=allocated''', self.event)
        self.sql('''INSERT INTO auction_presence(eventId,customerId,sessionHash,tabId,expiresAt)
            SELECT eventId,customerId,?,'capacity-test',DATEADD(hour,1,SYSUTCDATETIME())
            FROM auction_participant WHERE eventId=? AND seat>=7''', 'a'*64, self.event)
        newcomer=self.extra_participant()
        self.assert_error('room_full', self.presence, newcomer)
        self.presence(self.admin)
        self.assertEqual(self.sql('SELECT COUNT(*),COUNT(DISTINCT seat) FROM auction_participant WHERE eventId=? AND seat>=7', self.event), [(200,200)])
        self.assertEqual(self.sql('SELECT seat FROM auction_participant WHERE eventId=? AND customerId=?', self.event, int(self.admin['id'].split(':')[1])), [(-1,)])

    def test_failed_presence_rolls_back_offline_seat_reassignment(self):
        alice, bob = (int(a['id'].split(':')[1]) for a in (self.alice, self.bob))
        self.sql('UPDATE auction_participant SET seat=206 WHERE eventId=? AND customerId=?', self.event, alice)
        for index in range(4):
            self.sql('''INSERT INTO auction_presence(eventId,customerId,sessionHash,tabId,expiresAt)
                VALUES (?,?,?,?,DATEADD(second,60,SYSUTCDATETIME()))''', self.event, bob, 'b' * 64, f'occupied-tab-{index}')
        self.assert_error('too_many_tabs', self.presence, self.bob)
        self.assertEqual(self.sql('SELECT seat FROM auction_participant WHERE eventId=? AND customerId=?', self.event, alice), [(206,)])
        self.assertEqual(self.sql('SELECT seat FROM auction_participant WHERE eventId=? AND customerId=?', self.event, bob), [(None,)])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_presence WHERE eventId=?', self.event), [(4,)])
        # The same rollback guarantee applies when allocation uses a free gap.
        self.presence(self.alice)
        self.assert_error('too_many_tabs', self.presence, self.bob)
        self.assertEqual(self.sql('SELECT seat FROM auction_participant WHERE eventId=? AND customerId=?', self.event, bob), [(None,)])

    def test_state_poll_authentication_is_fresh_and_uses_the_signed_identity(self):
        from app import app
        customer = int(self.alice['id'].split(':')[1])
        with patch.dict(app.config, AUCTION_BACKEND='sql'), patch.dict(app.extensions, auction_backend=backend), \
                patch('gruk.routes.auction_live.current_user', side_effect=AssertionError('Duplicate poll authentication')):
            client = app.test_client()
            with client.session_transaction() as saved:
                saved.update(customer_id=customer, auth_version=1, authenticatedUser='gruk')
            state = client.get('/auction/live/state')
            self.assertEqual(state.status_code, 200)
            self.assertEqual(state.json['me']['id'], self.alice['id'])
            self.assertFalse(state.json['me']['is_admin'])
            self.assertNotIn('admin', state.json)
            self.sql('UPDATE customer SET authVersion=authVersion+1 WHERE customerId=?', customer)
            self.assertEqual(client.get('/auction/live/state').status_code, 401)
            with client.session_transaction() as saved:
                self.assertNotIn('customer_id', saved)
                saved.update(customer_id=customer, auth_version=2)
            self.assertEqual(client.get('/auction/live/state').status_code, 200)
            self.sql('UPDATE customer SET isActive=0 WHERE customerId=?', customer)
            self.assertEqual(client.get('/auction/live/state').status_code, 401)
            host = int(self.admin['id'].split(':')[1])
            with client.session_transaction() as saved:
                saved.update(customer_id=host, auth_version=1)
            self.assertTrue(client.get('/auction/live/state').json['me']['is_admin'])
            self.sql('UPDATE customer SET isAdmin=0 WHERE customerId=?', host)
            self.assertFalse(client.get('/auction/live/state').json['me']['is_admin'])
            for identity, version in ((True, 1), ('1', 1), (2147483648, 1), (host, True), (host, None)):
                with client.session_transaction() as saved:
                    saved.update(customer_id=identity, auth_version=version)
                self.assertEqual(client.get('/auction/live/state').status_code, 401)
        self.assertEqual(self.sql('SELECT balance FROM auction_participant WHERE eventId=? AND customerId=?',
                                 self.event, customer), [(100,)])

    def test_real_process_restart_recovers_once_and_http_ownership_survives(self):
        password = secrets.token_urlsafe(24)
        password_hash = hash_password(password)
        for actor in self.actors:
            self.sql('UPDATE customer SET password=? WHERE customerId=?',
                     password_hash, int(actor['id'].split(':')[1]))
        state = backend.get_room_state(self.admin)
        backend.perform_action(self.admin, self.payload('settings', settings={'bid_seconds': 60, 'bid_max_seconds': 120},
                                                        settings_revision=state['settings_revision']))
        round_id = self.open_round()
        server = AuctionServer()
        self.addCleanup(server.close)
        first_pid = server.start()
        alice, bob, host = [HttpSession(server.url) for _ in self.actors]
        for client, actor in zip((alice, bob, host), self.actors):
            client.login(actor['name'], password)
        self.assertEqual(host.state()['me']['id'], self.admin['id'])
        self.assertEqual(bob.state()['me']['id'], self.bob['id'])
        payload = self.payload('bid', round_id=round_id, amount=15)
        self.assertEqual(alice.json('/auction/live/action', payload, csrf=False)[0], 403)
        status, accepted = alice.json('/auction/live/action', payload)
        self.assertEqual(status, 200)
        self.assertEqual(accepted['status'], 'accepted')
        adjustment = self.adjustment_payload(amount=10)
        self.assertEqual(host.json('/auction/live/action', adjustment, csrf=False)[0], 403)
        self.assertEqual(bob.json('/auction/live/action', adjustment)[0], 403)
        self.assertEqual(host.json('/auction/live/action', adjustment)[1]['status'], 'queued')
        reset = self.payload('reset_room')
        self.assertEqual(host.json('/auction/live/action', reset)[1]['status'], 'queued')
        self.assertEqual(host.json('/auction/live/action', self.payload('pause'))[0], 200)

        # Terminate the actual HTTP/scheduler process, then expire the saved lot.
        server.stop(crash=True)
        self.close_bidding()
        self.sql('DELETE FROM auction_presence WHERE eventId=?', self.event)
        second_pid = server.start()
        self.assertNotEqual(first_pid, second_pid)
        # No browser poll or presence request drives recovery.
        until = time.monotonic() + 10
        while time.monotonic() < until:
            outcome = self.sql('SELECT outcome FROM auction_round WHERE roundId=?', round_id)[0][0]
            if outcome == 'sold':
                break
            time.sleep(0.1)
        self.assertEqual(outcome, 'sold')
        self.assertEqual(alice.state()['me']['balance'], 85)
        self.assertEqual(alice.state()['round']['id'], round_id)
        self.assertEqual(alice.json('/auction/live/action', payload)[1]['bid_id'], accepted['bid_id'])
        self.assertEqual(bob.json('/auction/live/winnings')[1]['winnings'], [])
        self.assertEqual(bob.request(f'/auction/live/winnings/{round_id}/image')[0], 404)
        self.assertEqual(alice.request(f'/auction/live/winnings/{round_id}/image')[0], 200)
        status, loot = alice.request('/listorder')
        self.assertEqual(status, 200)
        self.assertIn(b'auction-deed-card', loot)
        self.assertEqual(alice.request(f'/auction/live/winnings/{round_id}/deed')[0], 200)
        self.assertEqual(bob.request(f'/auction/live/winnings/{round_id}/deed')[0], 404)

        # A second restart preserves the committed award and the original receipt.
        server.stop()
        server.start()
        wins = alice.json('/auction/live/winnings')[1]['winnings']
        self.assertEqual([(win['round_id'], win['charge']) for win in wins], [(round_id, 15)])
        self.assertEqual(alice.state()['me']['balance'], 85)
        self.assertEqual(alice.json('/auction/live/action', payload)[1]['bid_id'], accepted['bid_id'])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_bid WHERE roundId=?', round_id), [(1,)])
        # The accepted reset survives both process restarts and drains the result.
        for expected_phase in ('results', 'waiting'):
            self.expire_phase()
            until = time.monotonic() + 5
            while time.monotonic() < until:
                if host.state()['phase'] == expected_phase:
                    break
                time.sleep(0.1)
            self.assertEqual(host.state()['phase'], expected_phase)
        self.assertEqual(host.json('/auction/live/action', reset)[1]['status'], 'applied')
        self.assertEqual((host.state()['generation'], host.state()['paused']), (2, True))
        self.assertEqual(host.json('/auction/live/action', adjustment)[1]['status'], 'applied')
        self.assertEqual(alice.state()['me']['balance'], 95)
        self.assertEqual(bob.state()['me']['balance'], 110)
        self.assertEqual(alice.request('/logout', {}, form=True)[0], 200)
        self.assertEqual(alice.json('/auction/live/state')[0], 401)
        alice.login(self.bob['name'], password)
        self.assertEqual(alice.state()['me']['id'], self.bob['id'])
        self.assertEqual(alice.json('/auction/live/winnings')[1]['winnings'], [])
        self.assertEqual(alice.request(f'/auction/live/winnings/{round_id}/image')[0], 404)

    def test_competing_bids_one_winner_and_duplicate_requests(self):
        round_id = self.open_round()
        payload = self.payload('bid', round_id=round_id, amount=10)

        def offer(actor):
            try:
                return backend.place_bid(actor, payload)
            except AuctionError as error:
                return error.code

        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(offer, (self.alice, self.bob)))
        self.assertEqual(sum(isinstance(result, dict) for result in results), 1)
        self.assertIn('too_low', results)
        winner = self.actors[next(index for index, result in enumerate(results) if isinstance(result, dict))]
        accepted = next(result for result in results if isinstance(result, dict))
        before = self.snapshot()
        self.assertEqual(backend.place_bid(winner, payload)['bid_id'], accepted['bid_id'])
        self.assertEqual(self.snapshot(), before)
        self.assert_error('request_conflict', backend.place_bid, winner, dict(payload, amount=15))
        self.close_bidding()
        with ThreadPoolExecutor(max_workers=4) as workers:
            awards = list(workers.map(lambda _: backend.settle_round(round_id, uuid4().hex), range(4)))
        self.assertTrue(all(award == awards[0] for award in awards))
        self.assertEqual(backend.get_room_state(winner)['me']['balance'], 90)
        self.assertEqual(len(backend.get_winnings(winner)), 1)
        self.assertEqual(backend.place_bid(winner, payload)['bid_id'], accepted['bid_id'])

    def test_settlement_rollback_restart_and_private_saved_artwork(self):
        round_id = self.open_round()
        self.bid(self.alice, 15, round_id)
        self.close_bidding()
        before = self.snapshot()
        encode = backend.encode

        def fail_result(value):
            if isinstance(value, dict) and 'outcome' in value:
                raise RuntimeError('test failure after balance update')
            return encode(value)

        with patch.object(backend, 'encode', side_effect=fail_result):
            with self.assertRaises(RuntimeError):
                backend.settle_round(round_id, uuid4().hex)
        self.assertEqual(self.snapshot(), before)
        importlib.reload(backend)
        backend.tick()
        award = backend.get_winnings(self.alice)[0]
        self.assertEqual(award['charge'], 15)
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 85)
        self.assertEqual(backend.get_winnings(self.bob), [])
        self.assert_error('not_owned', backend.owned_image, self.bob, round_id)
        self.assertEqual(backend.owned_image(self.alice, round_id)['slug'], 'thundergrumble')
        before = self.snapshot()
        for _ in range(3):
            backend.get_room_state(self.alice)
            backend.get_winnings(self.alice)
            backend.owned_image(self.alice, round_id)
        self.assertEqual(self.snapshot(), before)

    def test_deadline_funds_identity_and_admin_validation(self):
        round_id = self.open_round()
        self.assert_error('insufficient_funds', self.bid, dict(self.alice, balance=999999), 105, round_id)
        self.assert_error('invalid_input', self.bid, self.alice, True, round_id)
        self.assert_error('forbidden', backend.perform_action, dict(self.alice, is_admin=True), self.payload('pause'))
        self.assert_error('stale_generation', backend.place_bid, self.alice,
                          dict(self.payload('bid', round_id=round_id, amount=5), generation=0))
        self.bid(self.alice, 5, round_id)
        self.assert_error('already_leading', self.bid, self.alice, 10, round_id)
        self.close_bidding()
        self.assert_error('round_closed', self.bid, self.bob, 10, round_id)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 95)

    def test_unsold_and_vanished_have_no_charge_or_owned_art(self):
        round_id = self.open_round('unobtainium')
        self.bid(self.alice, 10, round_id)
        self.close_bidding()
        result = backend.settle_round(round_id, uuid4().hex)
        self.assertEqual((result['outcome'], result['charge']), ('vanished', 0))
        self.assert_error('not_owned', backend.owned_image, self.alice, round_id)
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 100)
        for _ in range(2):
            self.expire_phase()
            backend.tick()
        next_round = self.open_round()
        self.close_bidding()
        result = backend.settle_round(next_round, uuid4().hex)
        self.assertEqual((result['outcome'], result['charge'], result['winner_id']), ('unsold', 0, None))

    def test_settings_pause_reset_and_presence_keep_money_and_winnings(self):
        round_id = self.open_round()
        backend.perform_action(self.admin, self.payload('pause'))
        reset_payload = self.payload('reset_room')
        self.assertEqual(backend.perform_action(self.admin, reset_payload)['status'], 'queued')
        state = backend.get_room_state(self.admin)
        backend.perform_action(self.admin, self.payload('settings', settings={'opening': 20}, settings_revision=state['settings_revision']))
        state = backend.get_room_state(self.alice)
        self.assertEqual((state['round']['opening'], state['settings']['opening']), (5, 20))
        self.bid(self.alice, 5, round_id)
        self.close_bidding()
        backend.tick()
        for _ in range(2):
            self.expire_phase()
            backend.tick()
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'waiting')
        self.assertEqual(backend.perform_action(self.admin, reset_payload)['status'], 'applied')
        backend.perform_action(self.admin, reset_payload)
        self.assertEqual(backend.get_room_state(self.alice)['generation'], 2)
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 95)
        self.assertEqual(len(backend.get_winnings(self.alice)), 1)
        self.presence(self.alice, session='b' * 64)
        self.presence(self.alice, visible=False, session='a' * 64)
        roster = backend.get_room_state(self.alice)['roster']
        self.assertTrue(next(person for person in roster if person['id'] == self.alice['id'])['present'])

    def test_multiple_schedulers_and_empty_room_recovery(self):
        self.presence(self.alice)
        with ThreadPoolExecutor(max_workers=4) as workers:
            list(workers.map(lambda _: backend.tick(), range(4)))
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'gathering')
        self.expire_phase()
        with ThreadPoolExecutor(max_workers=4) as workers:
            list(workers.map(lambda _: backend.tick(), range(4)))
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_round WHERE eventId=? AND isCurrent=1', self.event), [(1,)])
        self.expire_phase()
        backend.tick()
        self.sql('DELETE FROM auction_presence WHERE eventId=?', self.event)
        self.close_bidding()
        importlib.reload(backend)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'celebration')
        for _ in range(2):
            self.expire_phase()
            backend.tick()
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'waiting')

    def test_manual_start_and_bid_extension_respect_the_hard_deadline(self):
        state = backend.get_room_state(self.admin)
        backend.perform_action(self.admin, self.payload('settings', settings={'auto_start': False},
                                                        settings_revision=state['settings_revision']))
        self.presence(self.alice)
        self.presence(self.bob)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'waiting')
        backend.perform_action(self.admin, self.payload('resume'))
        for _ in range(2):
            self.expire_phase()
            backend.tick()
        round_id = backend.get_room_state(self.alice)['round']['id']
        self.sql('''UPDATE auction_round SET bidStartedAt=DATEADD(second,-15,SYSUTCDATETIME()),
            bidDeadline=DATEADD(second,2,SYSUTCDATETIME()),hardDeadline=DATEADD(second,3,SYSUTCDATETIME())
            WHERE roundId=?''', round_id)
        before = backend.get_room_state(self.alice)['round']
        payload = self.payload('bid', round_id=round_id, amount=5)
        after = backend.place_bid(self.alice, payload)['state']['round']
        self.assertGreater(after['bid_deadline'], before['bid_deadline'])
        self.assertEqual(after['bid_deadline'], before['hard_deadline'])
        self.assertEqual(after['bid_started_at'], before['bid_started_at'])
        self.assertEqual(backend.place_bid(self.alice, payload)['state']['round']['bid_deadline'], after['bid_deadline'])

    def test_empty_introduction_sleeps_and_one_return_wakes_without_reopening_a_sale(self):
        self.presence(self.alice)
        backend.tick()
        self.expire_phase()
        backend.tick()
        first = backend.get_room_state(self.alice)['round']['id']
        self.empty_room()
        idle = self.sql('SELECT emptyDeadline,idleSleepSeconds FROM auction_room WHERE eventId=?', self.event)
        state = backend.get_room_state(self.admin)
        backend.perform_action(self.admin, self.payload('settings', settings={'grace_seconds': 120, 'sleep_seconds': 300},
                                                       settings_revision=state['settings_revision']))
        self.expire_phase()
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'introduction')
        self.assertEqual(self.sql('SELECT emptyDeadline,idleSleepSeconds FROM auction_room WHERE eventId=?', self.event), idle)
        self.expire_grace()
        with ThreadPoolExecutor(max_workers=3) as workers:
            list(workers.map(lambda _: backend.tick(), range(3)))
        state = backend.get_room_state(self.alice)
        self.assertEqual((state['phase'], state['round']), ('sleeping', None))
        self.assertAlmostEqual((state['deadline'] - state['server_time']) / 1000, 60, delta=2)
        self.presence(self.alice)
        # A live return wins even if the sleep deadline has expired before tick.
        self.expire_phase()
        backend.tick()
        wake = backend.get_room_state(self.alice)
        self.assertEqual(wake['phase'], 'waking')
        self.assertAlmostEqual((wake['deadline'] - wake['server_time']) / 1000, 3, delta=1)
        self.presence(self.bob)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['deadline'], wake['deadline'])
        self.expire_phase()
        backend.tick()
        self.assertNotEqual(backend.get_room_state(self.alice)['round']['id'], first)
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_bid WHERE eventId=?', self.event), [(0,)])

    def test_empty_room_drains_accepted_bid_and_results_before_sleep_and_reset(self):
        round_id = self.open_round()
        self.bid(self.alice, 15, round_id)
        self.empty_room()
        self.expire_grace()
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'bidding')
        self.close_bidding()
        with patch.object(backend, 'save_result', side_effect=RuntimeError('settlement unavailable')):
            with self.assertRaisesRegex(RuntimeError, 'settlement unavailable'):
                backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'bidding')
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 85)
        self.finish_result()
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'sleeping')
        self.expire_phase()
        with ThreadPoolExecutor(max_workers=4) as workers:
            list(workers.map(lambda _: backend.tick(), range(4)))
        state = backend.get_room_state(self.alice)
        self.assertEqual((state['phase'], state['generation'], state['me']['balance']), ('waiting', 2, 85))
        self.assertEqual(len(backend.get_winnings(self.alice)), 1)
        self.assertEqual(self.sql('SELECT startingEars,lineupPosition FROM auction_participant p JOIN auction_room r'
            ' ON r.eventId=p.eventId WHERE p.eventId=? AND p.customerId=?',
            self.event, int(self.alice['id'].split(':')[1])), [(100, 1)])
        self.presence(self.alice)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'gathering')

    def test_return_while_draining_cancels_sleep_and_uses_next_lot(self):
        round_id = self.open_round()
        self.bid(self.alice, 5, round_id)
        self.empty_room()
        self.expire_grace()
        self.close_bidding()
        backend.tick()
        self.presence(self.bob)
        backend.tick()
        self.assertIsNone(backend.get_room_state(self.alice)['empty_deadline'])
        self.finish_result()
        backend.tick()
        state = backend.get_room_state(self.bob)
        self.assertEqual(state['phase'], 'introduction')
        self.assertNotEqual(state['round']['id'], round_id)
        self.assertEqual(state['generation'], 1)

    def test_pause_unstarted_round_and_queued_reset_retry_preserve_manual_pause(self):
        self.presence(self.alice)
        backend.tick()
        self.expire_phase()
        backend.tick()
        backend.perform_action(self.admin, self.payload('pause'))
        self.expire_phase()
        backend.tick()
        state = backend.get_room_state(self.alice)
        self.assertEqual((state['phase'], state['round'], state['paused']), ('waiting', None, True))
        backend.perform_action(self.admin, self.payload('resume'))
        self.expire_phase()
        backend.tick()
        self.expire_phase()
        backend.tick()
        round_id = backend.get_room_state(self.alice)['round']['id']
        self.bid(self.alice, 5, round_id)
        reset = self.payload('reset_room')
        with ThreadPoolExecutor(max_workers=3) as workers:
            replies = list(workers.map(lambda _: backend.perform_action(self.admin, reset), range(3)))
        self.assertTrue(all(reply['status'] == 'queued' for reply in replies))
        self.assertEqual(len(backend.get_room_state(self.admin)['admin']['pending_actions']), 1)
        self.assertNotIn('admin', backend.get_room_state(self.alice))
        backend.perform_action(self.admin, self.payload('pause'))
        self.close_bidding()
        backend.tick()
        self.finish_result()
        self.assertEqual(backend.perform_action(self.admin, reset)['status'], 'applied')
        state = backend.get_room_state(self.alice)
        self.assertEqual((state['generation'], state['paused'], state['phase']), (2, True, 'waiting'))
        self.assertEqual(state['me']['balance'], 95)
        self.assert_error('stale_generation', backend.perform_action, self.admin,
                          dict(reset, request_id=uuid4().hex))

    def test_restrict_leader_prevents_future_bids_but_honors_accepted_offer(self):
        round_id = self.open_round()
        self.bid(self.alice, 5, round_id)
        payload = self.payload('restrict', actor_id=self.alice['id'], restricted=True)
        self.assert_error('forbidden', backend.perform_action, dict(self.bob, is_admin=True), payload)
        backend.perform_action(self.admin, payload)
        backend.perform_action(self.admin, payload)
        self.assert_error('restricted', self.bid, self.alice, 15, round_id)
        self.assert_error('invalid_input', backend.perform_action, self.admin,
                          self.payload('restrict', actor_id=self.admin['id'], restricted=True))
        self.close_bidding()
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 95)
        self.assertEqual(backend.get_winnings(self.alice)[0]['round_id'], round_id)
        backend.perform_action(self.admin, self.payload('restrict', actor_id=self.alice['id'], restricted=False))
        self.assertTrue(backend.get_room_state(self.alice)['me']['eligible'])

    def test_reset_failure_rolls_back_operation_room_and_receipt_then_retries_once(self):
        self.presence(self.alice)
        reset = self.payload('reset_room')
        before = self.snapshot()
        apply_reset = backend.lifecycle.reset

        def fail(*args):
            apply_reset(*args)
            raise RuntimeError('reset interrupted')

        with patch.object(backend.lifecycle, 'reset', side_effect=fail):
            with self.assertRaisesRegex(RuntimeError, 'reset interrupted'):
                backend.perform_action(self.admin, reset)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(backend.perform_action(self.admin, reset)['status'], 'applied')
        self.assertEqual(backend.perform_action(self.admin, reset)['state']['generation'], 2)

    def test_balance_grant_freezes_offline_recipients_and_applies_once_after_charge(self):
        # Neither customer has an assigned seat yet; both must be in the preview.
        preview = backend.get_room_state(self.admin)['admin']['balance_preview']
        self.assertEqual((preview['customers']['count'], preview['all']['count'], preview['all_admin']['count']), (2, 9, 10))
        round_id = self.open_round()
        self.bid(self.alice, 15, round_id)
        self.presence(self.bob, visible=False)
        grant = self.adjustment_payload()
        with ThreadPoolExecutor(max_workers=3) as workers:
            replies = list(workers.map(lambda _: backend.adjust_auction_balances(self.admin, grant), range(3)))
        self.assertTrue(all(reply['status'] == 'queued' for reply in replies))
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 100)
        late = self.extra_participant()
        self.close_bidding()
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 85)
        self.finish_result()
        self.assertEqual(backend.adjust_auction_balances(self.admin, grant)['status'], 'applied')
        self.assertEqual([backend.get_room_state(actor)['me']['balance'] for actor in self.actors], [105, 120, 100, 50])
        self.assertEqual(backend.get_room_state(late)['me']['balance'], 50)
        self.assertEqual(self.sql('SELECT balance FROM auction_npc_participant WHERE eventId=?', self.event), [(100,)] * 7)
        audit = self.sql('SELECT beforeBalance,afterBalance FROM auction_adjustment_row WHERE eventId=? ORDER BY customerId', self.event)
        self.assertEqual(audit, [(85, 105), (100, 120)])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_adjustment_batch WHERE eventId=?', self.event), [(1,)])
        self.assertNotIn('admin', backend.get_room_state(self.alice))

    def test_changed_preview_rejects_before_queue_and_retry_payload_cannot_change(self):
        payload = self.adjustment_payload()
        self.extra_participant()
        before = self.snapshot()
        self.assert_error('recipients_changed', backend.perform_action, self.admin, payload)
        self.assertEqual(self.snapshot(), before)
        payload = self.adjustment_payload()
        self.assertEqual(backend.perform_action(self.admin, payload)['status'], 'applied')
        before = self.snapshot()
        self.assert_error('request_conflict', backend.perform_action, self.admin, dict(payload, amount=25))
        self.assertEqual(self.snapshot(), before)

    def test_reset_restores_saved_allowance_without_rerolling_or_removing_awards(self):
        round_id = self.open_round()
        self.bid(self.alice, 15, round_id)
        payload = self.adjustment_payload(mode='reset')
        backend.perform_action(self.admin, payload)
        self.close_bidding()
        backend.tick()
        self.finish_result()
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 100)
        self.assertEqual(backend.get_winnings(self.alice)[0]['charge'], 15)
        self.assertEqual(self.sql('SELECT beforeBalance,afterBalance,targetBalance FROM auction_adjustment_row WHERE eventId=? ORDER BY customerId', self.event),
                         [(85, 100, 100), (100, 100, 100)])

    def test_overflow_fails_whole_batch_and_never_replays_after_balance_changes(self):
        bob_id = int(self.bob['id'].split(':')[1])
        self.sql('UPDATE auction_participant SET balance=999999 WHERE eventId=? AND customerId=?', self.event, bob_id)
        payload = self.adjustment_payload(amount=5)
        result = backend.perform_action(self.admin, payload)
        self.assertEqual(result['status'], 'failed')
        self.assertIn('Nobody received', result['error'])
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 100)
        self.assertEqual(self.sql('SELECT beforeBalance,afterBalance FROM auction_adjustment_row WHERE eventId=?', self.event), [(None, None)] * 2)
        self.sql('UPDATE auction_participant SET balance=100 WHERE eventId=? AND customerId=?', self.event, bob_id)
        self.assertEqual(backend.perform_action(self.admin, payload)['status'], 'failed')
        backend.tick()
        self.assertEqual(backend.get_room_state(self.bob)['me']['balance'], 100)

    def test_balance_batch_sql_failure_rolls_back_every_recipient_and_retries(self):
        round_id = self.open_round()
        self.bid(self.alice, 5, round_id)
        payload = self.adjustment_payload()
        backend.perform_action(self.admin, payload)
        self.close_bidding()
        backend.tick()
        self.expire_phase()
        backend.tick()
        self.expire_phase()
        before = self.snapshot()
        real_connect = backend.get_connection

        class Cursor:
            def __init__(self, cursor):
                self.cursor, self.count = cursor, 0

            def execute(self, sql, *args):
                if 'UPDATE auction_adjustment_row SET beforeBalance' in sql:
                    self.count += 1
                    if self.count == 2:
                        raise RuntimeError('mid-batch write failure')
                result = self.cursor.execute(sql, *args)
                return self if result is self.cursor else result

            def __getattr__(self, name):
                return getattr(self.cursor, name)

            def __iter__(self):
                return iter(self.cursor)

        class Connection:
            def __init__(self):
                self.connection = real_connect()

            def cursor(self):
                return Cursor(self.connection.cursor())

            def __getattr__(self, name):
                return getattr(self.connection, name)

        with patch.object(backend, 'get_connection', side_effect=Connection):
            with self.assertRaisesRegex(RuntimeError, 'mid-batch write failure'):
                backend.tick()
        self.assertEqual(self.snapshot(), before)
        with ThreadPoolExecutor(max_workers=3) as workers:
            list(workers.map(lambda _: backend.tick(), range(3)))
        self.assertEqual(backend.perform_action(self.admin, payload)['status'], 'applied')
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 115)
        self.assertEqual(backend.get_room_state(self.bob)['me']['balance'], 120)

    def test_balance_scope_admin_npc_and_input_validation(self):
        payload = self.adjustment_payload(scope='npcs', include_admin=True, amount=5)
        self.assert_error('forbidden', backend.perform_action, dict(self.alice, is_admin=True), payload)
        backend.perform_action(self.admin, payload)
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 100)
        self.assertEqual(backend.get_room_state(self.admin)['me']['balance'], 105)
        self.assertEqual(self.sql('SELECT balance FROM auction_npc_participant WHERE eventId=?', self.event), [(105,)] * 7)
        for changes in ({'mode': 'wrong'}, {'scope': 'single'}, {'include_admin': 1}, {'amount': True}, {'amount': -5},
                        {'reason': ''}, {'reason': 'x' * 161}, {'reason': '\U0001f600' * 81}, {'reason': '\ud800'},
                        {'reason': 'bad\nreason'}, {'recipient_token': 'forged'},
                        {'mode': 'npc_refill', 'scope': 'customers'}, {'mode': 'npc_refill', 'scope': 'npcs'}):
            invalid = dict(self.adjustment_payload(), **changes)
            before = self.snapshot()
            with self.assertRaises(AuctionError):
                backend.perform_action(self.admin, invalid)
            self.assertEqual(self.snapshot(), before)

    def test_npc_refill_captures_preset_and_customer_reset_cannot_touch_it(self):
        # NPC policies remain disabled in the public SQL settings until their
        # bidding implementation lands. Exercise the ledger's stored preset.
        rules = dict(backend.BASIC_SETTINGS, difficulty='hard')
        self.sql('UPDATE auction_room SET settings=? WHERE eventId=?', backend.encode(rules), self.event)
        self.open_round()
        payload = self.adjustment_payload(mode='npc_refill', scope='npcs')
        backend.perform_action(self.admin, payload)
        rules['difficulty'] = 'easy'
        self.sql('UPDATE auction_room SET settings=? WHERE eventId=?', backend.encode(rules), self.event)
        self.close_bidding()
        backend.tick()
        self.finish_result()
        self.assertEqual(self.sql('SELECT balance FROM auction_npc_participant WHERE eventId=?', self.event), [(150,)] * 7)
        self.assertEqual(self.sql('SELECT beforeBalance,afterBalance,targetBalance FROM auction_adjustment_row WHERE eventId=?', self.event),
                         [(100, 150, 150)] * 7)
        backend.perform_action(self.admin, self.adjustment_payload(mode='reset'))
        self.assertEqual(self.sql('SELECT balance FROM auction_npc_participant WHERE eventId=?', self.event), [(150,)] * 7)

    def test_catalogue_reimport_cannot_rewrite_open_round_or_owned_award(self):
        round_id = self.open_round()
        saved_item = backend.get_room_state(self.alice)['round']['item']
        self.assertIn('deed', saved_item)
        items = load_catalogue()
        items[0].update(name='Replacement catalogue name', npc_interest='highest', unsold_comment='Changed comment.')
        items[0]['deed']['title'] = 'Replacement deed title'
        connection = get_connection()
        try:
            import_catalogue(connection.cursor(), items, self.event)
            connection.commit()
            self.assertEqual(backend.get_room_state(self.alice)['round']['item'], saved_item)
            self.bid(self.alice, 5, round_id)
            self.close_bidding()
            backend.tick()
            owned = backend.owned_deed(self.alice, round_id)
            self.assertEqual(owned['item'], saved_item)
            self.assertIs(owned['simulation'], False)
            self.assert_error('not_owned', backend.owned_deed, self.bob, round_id)
            import_catalogue(connection.cursor(), load_catalogue(), self.event)
            connection.commit()
            self.assertEqual(backend.owned_deed(self.alice, round_id), owned)
            self.assertEqual(backend.owned_image(self.alice, round_id), saved_item)
            self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_award WHERE eventId=?', self.event), [(1,)])
        finally:
            import_catalogue(connection.cursor(), load_catalogue(), self.original)
            connection.commit()
            connection.close()

    def test_failed_award_insert_rolls_back_charge_and_settlement(self):
        round_id = self.open_round()
        self.bid(self.alice, 5, round_id)
        self.close_bidding()
        before = self.snapshot()
        real_connect = backend.get_connection

        class Cursor:
            def __init__(self, cursor):
                self.cursor = cursor

            def execute(self, sql, *parameters):
                if 'INSERT INTO auction_award' in sql:
                    raise RuntimeError('Injected award failure after debit')
                self.cursor.execute(sql, *parameters)
                return self

            def __iter__(self):
                return iter(self.cursor)

            def __getattr__(self, key):
                return getattr(self.cursor, key)

        class Connection:
            def __init__(self):
                self.connection = real_connect()

            def cursor(self):
                return Cursor(self.connection.cursor())

            def __getattr__(self, key):
                return getattr(self.connection, key)

        with patch.object(backend, 'get_connection', Connection), self.assertRaisesRegex(RuntimeError, 'Injected award'):
            backend.tick()
        self.assertEqual(self.snapshot(), before)
        with ThreadPoolExecutor(max_workers=3) as workers:
            list(workers.map(lambda _: backend.tick(), range(3)))
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 95)
        self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_award WHERE eventId=?', self.event), [(1,)])
