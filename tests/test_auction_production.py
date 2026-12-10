"""Production role permissions and shared health on disposable SQL."""
from contextlib import contextmanager
import os
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch

from flask import Flask
from auction_sql_fixture import SqlFixture
from gruk.auction import sql_backend as backend, health, deed_queue, deed_worker
from gruk.auction.permissions import grant_scheduler, grant_renderer
from gruk.auction.runtime import configure_auction, start_scheduler
from gruk.database.connection import get_connection
from gruk.deployment import grant_runtime_permissions
from gruk.security.limits import BurstGuard


class ProductionAuctionTests(unittest.TestCase):
    def setUp(self):
        self.fixture = SqlFixture(os.environ['DB_NAME'])
        self.addCleanup(self.fixture.close)
        self.core = self.fixture.core
        connection = get_connection()
        try:
            cursor = connection.cursor()
            for user in ('gruk_app', 'gruk_scheduler', 'gruk_renderer'):
                cursor.execute(f"IF USER_ID('{user}') IS NULL CREATE USER [{user}] WITHOUT LOGIN")
            grant_runtime_permissions(cursor)
            grant_scheduler(cursor)
            grant_renderer(cursor)
            connection.commit()
        finally:
            connection.close()

    @contextmanager
    def role(self, user):
        if user not in ('gruk_app', 'gruk_scheduler', 'gruk_renderer'):
            raise ValueError('Unknown fixture role')

        class Connection:
            def __init__(self, **options):
                self.connection = get_connection(**options)
                self.connection.execute(f"EXECUTE AS USER='{user}'")

            def close(self):
                try:
                    self.connection.execute('REVERT')
                    self.connection.commit()
                finally:
                    self.connection.close()

            def __getattr__(self, name):
                return getattr(self.connection, name)

        with patch.object(backend, 'get_connection', Connection), patch.object(health, 'get_connection', Connection), \
                patch.object(deed_queue, 'get_connection', Connection), \
                patch.dict(os.environ, APP_ENV='production'):
            yield

    def test_restricted_roles_complete_bid_settlement_and_owned_reads(self):
        round_id = self.core.open_round()
        with self.role('gruk_app'):
            self.assertTrue(backend.get_room_state(self.core.alice)['available'])
            renewed = self.core.presence(self.core.alice)['state']
            self.assertTrue(renewed['available'])
            self.core.bid(self.core.alice, 5, round_id)
        self.core.close_bidding()
        with self.role('gruk_scheduler'):
            backend.tick()
            health.require_healthy()
        with self.role('gruk_app'):
            self.assertEqual(backend.get_room_state(self.core.alice)['me']['balance'], 95)
            self.assertEqual(backend.owned_deed(self.core.alice, round_id)['charge'], 5)

    def test_restricted_host_queues_and_scheduler_creates_class_actors(self):
        with self.role('gruk_scheduler'):
            backend.tick()
        with self.role('gruk_app'):
            backend.perform_action(self.core.admin, self.core.payload('queue_class_demo'))
            self.core.presence(self.core.alice)
        with self.role('gruk_scheduler'):
            backend.tick()
        with self.role('gruk_app'):
            state = backend.get_room_state(self.core.alice)
            self.assertTrue(state['settings']['demo_mode'])
            self.assertEqual(state['upcoming_item']['slug'], 'thundergrumble')
            self.assertEqual(state['me']['balance'], 200)
            self.assertEqual(state['me']['class_demo_bonus'], 100)
        self.assertEqual(self.core.sql('SELECT COUNT(*) FROM auction_npc_participant WHERE eventId=?', self.core.event)[0][0], 49)

    def test_stale_health_closes_mutations_but_keeps_owned_reads_and_recovers(self):
        round_id = self.core.open_round()
        self.core.sql('UPDATE auction_scheduler_state SET heartbeatAt=DATEADD(second,-10,SYSUTCDATETIME()) WHERE eventId=?', self.core.event)
        with self.role('gruk_app'):
            self.assertFalse(backend.get_room_state(self.core.alice)['available'])
            self.assertEqual(backend.get_winnings(self.core.alice), [])
            self.core.assert_error('unavailable', self.core.bid, self.core.alice, 5, round_id)
            self.core.assert_error('unavailable', self.core.presence, self.core.alice)
        with self.role('gruk_scheduler'):
            backend.tick()
        with self.role('gruk_app'):
            self.core.bid(self.core.alice, 5, round_id)
            with self.assertRaises(Exception):
                health.failed()
        with self.role('gruk_scheduler'):
            health.failed()
        with self.role('gruk_app'):
            self.assertFalse(backend.get_room_state(self.core.alice)['available'])

    def test_scheduler_cannot_read_passwords_or_modify_roles_and_web_cannot_publish_health(self):
        for user, forbidden in (
                ('gruk_renderer', ('SELECT password FROM customer', 'SELECT balance FROM auction_participant',
                                   'UPDATE auction_award SET charge=0 WHERE 1=0',
                                   'UPDATE auction_participant SET balance=0 WHERE 1=0',
                                   'INSERT INTO auction_bid DEFAULT VALUES',
                                   'UPDATE auction_scheduler_state SET heartbeatAt=SYSUTCDATETIME()')),
                ('gruk_scheduler', ('SELECT password FROM customer', 'UPDATE customer SET isAdmin=1 WHERE 1=0',
                                    'UPDATE auction_award SET charge=0 WHERE 1=0')),
                ('gruk_app', ('UPDATE auction_scheduler_state SET heartbeatAt=SYSUTCDATETIME()',
                              "UPDATE auction_presence SET tabId='forbidden-change' WHERE 1=0",
                              'UPDATE customer SET isAdmin=1 WHERE 1=0',
                              'UPDATE auction_award SET charge=0 WHERE 1=0',
                              'UPDATE auction_patron_history SET misses=2 WHERE 1=0',
                              "UPDATE auction_patron_decision SET status='cancelled' WHERE 1=0",
                              'UPDATE auction_round SET dialogueState=NULL WHERE 1=0',
                              'UPDATE auction_round SET dialogueNextAt=NULL WHERE 1=0',
                              'UPDATE auction_round SET charge=0 WHERE 1=0'))):
            with self.role(user):
                for query in forbidden:
                    connection = backend.get_connection()
                    try:
                        with self.assertRaises(Exception, msg=query):
                            connection.execute(query)
                        connection.rollback()
                    finally:
                        connection.close()

    def test_renderer_role_renders_saved_award_and_web_reads_shared_file(self):
        round_id = self.core.open_round()
        with self.role('gruk_app'):
            self.core.bid(self.core.alice, 5, round_id)
        self.core.close_bidding()
        with self.role('gruk_scheduler'):
            backend.tick()
        result = backend.owned_deed(self.core.alice, round_id)
        with TemporaryDirectory() as directory, patch.dict(os.environ, DEED_CACHE_DIR=directory):
            with self.role('gruk_renderer'):
                deed_queue.recover_previews()
                deed_worker.render(deed_queue.claim())
            with self.role('gruk_app'), deed_queue.image(result, variant='preview') as image:
                self.assertGreater(len(image.read()), 1000)

    def test_restricted_roles_queue_plan_and_deliver_private_host_patron(self):
        self.core.presence(self.core.admin)
        self.core.open_round()
        with self.role('gruk_app'):
            backend.perform_action(self.core.admin, self.core.payload('patron_test'))
        self.core.close_bidding()
        with self.role('gruk_scheduler'):
            backend.tick()
        self.core.expire_phase()
        with self.role('gruk_scheduler'):
            backend.tick()
        with self.role('gruk_app'):
            decision = backend.get_room_state(self.core.admin)['patron']
            self.assertEqual(decision['status'], 'scheduled')
            self.assertIsNone(backend.get_room_state(self.core.alice)['patron'])
        self.core.sql('''UPDATE auction_patron_decision SET plannedAt=DATEADD(second,-20,SYSUTCDATETIME()),
            startsAt=DATEADD(second,-10,SYSUTCDATETIME()),endsAt=DATEADD(second,30,SYSUTCDATETIME()) WHERE eventId=?''', self.core.event)
        self.core.sql('UPDATE auction_room SET deadline=DATEADD(second,30,SYSUTCDATETIME()) WHERE eventId=?', self.core.event)
        with self.role('gruk_scheduler'):
            backend.tick()
        with self.role('gruk_app'):
            state = backend.get_room_state(self.core.admin)
            self.assertEqual(state['patron']['status'], 'granted')
            self.assertEqual(state['me']['balance'], 100 + decision['amount'])

    def test_failed_tick_cannot_commit_a_healthy_heartbeat(self):
        round_id = self.core.open_round()
        self.core.bid(self.core.alice, 5, round_id)
        self.core.close_bidding()
        before = self.core.sql('SELECT heartbeatAt,failedAt FROM auction_scheduler_state WHERE eventId=?', self.core.event)
        with self.fixture.fail_statement('INSERT INTO auction_award'), self.assertRaises(RuntimeError):
            backend.tick()
        self.assertEqual(self.core.sql('SELECT heartbeatAt,failedAt FROM auction_scheduler_state WHERE eventId=?', self.core.event), before)

    def test_missing_timed_deadline_cannot_publish_health_or_change_accepted_bid(self):
        round_id = self.core.open_round()
        self.core.bid(self.core.alice, 5, round_id)
        before = self.core.sql('SELECT heartbeatAt,failedAt FROM auction_scheduler_state WHERE eventId=?', self.core.event)
        for phase in ('gathering', 'waking', 'introduction', 'bidding', 'celebration', 'results', 'sleeping'):
            with self.subTest(phase=phase):
                self.core.sql('UPDATE auction_room SET phase=?,deadline=NULL WHERE eventId=?', phase, self.core.event)
                with self.role('gruk_scheduler'):
                    self.core.assert_error('unavailable', backend.tick)
                self.assertEqual(self.core.sql('SELECT heartbeatAt,failedAt FROM auction_scheduler_state WHERE eventId=?', self.core.event), before)
                self.assertEqual(self.core.sql('SELECT COUNT(*) FROM auction_award WHERE roundId=?', round_id)[0][0], 0)
        # Restore the saved bidding deadline, then settle the original offer once.
        self.core.sql("UPDATE auction_room SET phase='bidding',deadline=SYSUTCDATETIME() WHERE eventId=?", self.core.event)
        self.core.close_bidding()
        with self.role('gruk_scheduler'):
            backend.tick()
            backend.tick()
        self.assertEqual(backend.get_room_state(self.core.alice)['me']['balance'], 95)
        self.assertEqual(self.core.sql('SELECT COUNT(*) FROM auction_award WHERE roundId=?', round_id)[0][0], 1)

    def test_restricted_scheduler_publishes_shared_speech_and_juice(self):
        self.core.presence(self.core.alice)
        self.core.presence(self.core.bob)
        with self.role('gruk_scheduler'):
            backend.tick()
        self.core.expire_phase()
        with self.role('gruk_scheduler'):
            backend.tick()
        self.core.expire_phase()
        with self.role('gruk_scheduler'):
            backend.tick()
        self.core.sql('''UPDATE auction_round SET itemSnapshot=JSON_MODIFY(itemSnapshot,'$.lines',
            JSON_QUERY('[{"cue":"idle","text":"A shared production line."}]')),dialogueState=NULL,
            dialogueNextAt=DATEADD(second,-1,SYSUTCDATETIME()) WHERE eventId=? AND isCurrent=1''', self.core.event)
        with self.role('gruk_scheduler'):
            backend.tick()
        with self.role('gruk_app'):
            a, b = backend.get_room_state(self.core.alice), backend.get_room_state(self.core.bob)
            self.assertEqual(a['round']['dialogue']['text'], 'A shared production line.')
            self.assertEqual(a['round']['dialogue'], b['round']['dialogue'])
            self.assertEqual(a['juice'], dict(level=0, available=False))


class ProductionBoundaryTests(unittest.TestCase):
    def test_production_sql_uses_restricted_web_role_and_no_worker_scheduler(self):
        app = Flask(__name__)
        app.config['PRODUCTION'] = True
        with patch.dict(os.environ, AUCTION_BACKEND='sql', DB_USER='gruk_app'):
            configure_auction(app)
            with self.assertRaisesRegex(ValueError, 'supervised'):
                start_scheduler(app)
        for user in ('sa', 'gruk_scheduler'):
            with patch.dict(os.environ, AUCTION_BACKEND='sql', DB_USER=user), self.assertRaises(ValueError):
                configure_auction(app)

    def test_polling_budget_is_separate_bounded_and_survives_cookie_churn(self):
        guard = BurstGuard()
        for tick in range(10):
            for customer in range(100):
                self.assertEqual(guard.consume(str(customer), 'classroom', classroom=True, state_poll=True), 0)
        for customer in range(100):
            self.assertEqual(guard.consume(str(customer), 'classroom', classroom=True), 0)
        for tick in range(10):
            for customer in range(100):
                self.assertEqual(guard.consume(str(customer), 'classroom', classroom=True, state_poll=True), 0)
        self.assertGreater(guard.consume('fresh-cookie', 'classroom', classroom=True, state_poll=True), 0)
        self.assertEqual(guard.consume('other-class', 'another-ip', classroom=True, state_poll=True), 0)
