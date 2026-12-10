"""Saved private patron decisions, transactional credits and recovery on SQL."""
from concurrent.futures import ThreadPoolExecutor
import os
import unittest
from unittest.mock import patch

from auction_sql_fixture import SqlFixture
from gruk.auction import sql_backend as backend


class SqlPatronTests(unittest.TestCase):
    def setUp(self):
        self.fixture = SqlFixture(os.environ['DB_NAME'])
        self.addCleanup(self.fixture.close)
        self.core = self.fixture.core
        self.alice, self.bob, self.admin = self.core.actors
        self.event = self.core.event
        self.sql = self.core.sql
        self.settings(patron_enabled=True, patron_chance=100, patron_min=55, patron_max=55,
                      result_seconds=15)
        self.fixture.set_balance(self.alice['id'], 10)
        self.fixture.set_balance(self.bob['id'], 200)

    def settings(self, **changes):
        state = backend.get_room_state(self.admin)
        backend.perform_action(self.admin, self.core.payload('settings', settings=changes,
                               settings_revision=state['settings_revision']))

    def decision(self, actor=None):
        customer = int((actor or self.alice)['id'].split(':')[1])
        return self.sql('''SELECT status,amount,beforeBalance,afterBalance,completedNumber,isTest
            FROM auction_patron_decision WHERE eventId=? AND customerId=? ORDER BY roundId''', self.event, customer)

    def results(self, slug='thundergrumble', winner=None):
        round_id = self.core.open_round(slug)
        if winner:
            self.core.bid(winner, 5, round_id)
        self.core.close_bidding()
        backend.tick()
        self.core.expire_phase()
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'results')
        return round_id

    def due(self, *, expired=False):
        # Move the disposable fixture's whole saved window, preserving constraints.
        end = -1 if expired else 30
        self.sql(f'''UPDATE auction_patron_decision SET plannedAt=DATEADD(second,-20,SYSUTCDATETIME()),
            startsAt=DATEADD(second,-10,SYSUTCDATETIME()),endsAt=DATEADD(second,{end},SYSUTCDATETIME())
            WHERE eventId=? AND status='scheduled' ''', self.event)
        self.sql(f'UPDATE auction_room SET deadline=DATEADD(second,{end},SYSUTCDATETIME()) WHERE eventId=?', self.event)

    def next_round(self):
        self.core.expire_phase()
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['phase'], 'waiting')

    @patch('gruk.auction.sql_patron.random', return_value=0)
    def test_demo_stranger_can_help_below_400_but_not_at_400(self, _):
        self.settings(demo_mode=True)
        self.core.presence(self.alice)
        self.core.presence(self.bob)
        backend.tick()  # Grant entry allowances before modelling later spent balances.
        self.fixture.set_balance(self.alice['id'], 399)
        self.fixture.set_balance(self.bob['id'], 400)
        self.results()
        self.assertEqual(backend.get_room_state(self.alice)['patron']['status'], 'scheduled')
        self.assertIsNone(backend.get_room_state(self.bob)['patron'])
        self.due()
        backend.tick()
        self.assertEqual(self.decision(), [('granted', 55, 399, 454, 1, False)])
        self.assertEqual(backend.get_room_state(self.bob)['me']['balance'], 400)

    @patch('gruk.auction.sql_patron.random', return_value=0)
    def test_saved_private_decision_and_concurrent_delivery_credit_exactly_once(self, chance):
        self.results()
        own = backend.get_room_state(self.alice)['patron']
        self.assertEqual((own['status'], own['amount']), ('scheduled', 55))
        self.assertIsNone(backend.get_room_state(self.bob)['patron'])
        self.assertIsNone(backend.get_room_state(self.admin)['patron'])
        self.assertEqual(self.decision(), [('scheduled', 55, None, None, 1, False)])
        before = self.core.snapshot()
        for _ in range(3):
            backend.get_room_state(self.alice)
        self.assertEqual(self.core.snapshot(), before)
        backend.tick()
        self.assertEqual(backend.get_room_state(self.alice)['me']['balance'], 10)
        self.fixture.restart_backend()
        self.assertEqual(backend.get_room_state(self.alice)['patron']['id'], own['id'])
        self.due()
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda _: backend.tick(), range(8)))
        self.assertEqual(self.decision(), [('granted', 55, 10, 65, 1, False)])
        self.assertEqual(self.sql("SELECT source,amount,status FROM auction_adjustment_batch WHERE eventId=?", self.event),
                         [('patron', 55, 'applied')])
        self.assertEqual(self.sql('SELECT beforeBalance,afterBalance FROM auction_adjustment_row WHERE eventId=?', self.event), [(10, 65)])
        self.assertEqual(self.sql('SELECT startingEars FROM auction_participant WHERE eventId=?', self.event), [(100,)] * 3)
        self.assertEqual(backend.get_winnings(self.alice), [])
        self.assertEqual(chance.call_count, 1)

    @patch('gruk.auction.sql_patron.random', return_value=0)
    def test_credit_failure_rolls_back_balance_history_decision_and_audit(self, _):
        self.results()
        self.due()
        before = self.core.snapshot()
        for prefix in ('UPDATE auction_participant SET balance=', 'INSERT INTO auction_adjustment_row',
                       "UPDATE auction_patron_decision SET status='granted'", 'UPDATE auction_patron_history SET misses=0,lastGrantedNumber='):
            with self.subTest(prefix=prefix), self.fixture.fail_statement(prefix, after=True), self.assertRaises(RuntimeError):
                backend.tick()
            self.assertEqual(self.core.snapshot(), before)
        backend.tick()
        self.assertEqual(self.decision()[0][:4], ('granted', 55, 10, 65))

    @patch('gruk.auction.sql_patron.random', return_value=1)
    def test_planning_failure_cannot_commit_a_miss_or_phase_transition(self, _):
        self.core.open_round()
        self.core.close_bidding()
        backend.tick()
        self.core.expire_phase()
        before = self.core.snapshot()
        with self.fixture.fail_statement('INSERT INTO auction_patron_decision', after=True), self.assertRaises(RuntimeError):
            backend.tick()
        self.assertEqual(self.core.snapshot(), before)
        backend.tick()
        self.assertEqual(self.decision()[0][0], 'passed')
        self.assertEqual(self.sql('SELECT misses FROM auction_patron_history WHERE eventId=?', self.event), [(1,)])

    @patch('gruk.auction.sql_patron.random', return_value=1)
    def test_pity_and_cooldown_survive_restart_and_room_reset(self, chance):
        for _ in range(2):
            self.results()
            self.next_round()
        self.fixture.restart_backend()
        backend.perform_action(self.admin, self.core.payload('reset_room'))
        self.results()
        self.assertEqual([row[0] for row in self.decision()], ['passed', 'passed', 'scheduled'])
        self.assertEqual(chance.call_count, 2)
        self.due()
        backend.tick()
        self.assertEqual(self.sql('SELECT misses,lastGrantedNumber FROM auction_patron_history WHERE eventId=?', self.event), [(0, 3)])
        self.next_round()
        self.fixture.set_balance(self.alice['id'], 0)
        for _ in range(2):
            self.results()
            self.next_round()
        self.assertEqual(len(self.decision()), 3)
        self.results()
        self.assertEqual(self.decision()[-1][4], 6)

    @patch('gruk.auction.sql_patron.random', return_value=0)
    def test_delivery_rechecks_presence_eligibility_active_funds_and_window(self, _):
        changes = (
            ('away', 'DELETE FROM auction_presence WHERE eventId=? AND customerId=?', ()),
            ('restricted', 'UPDATE auction_participant SET isEligible=0 WHERE eventId=? AND customerId=?', ()),
            ('funded', 'UPDATE auction_participant SET balance=200 WHERE eventId=? AND customerId=?', ()),
            ('expired', None, ()),
        )
        # Each cancelled round remains in history; no cooldown starts on cancellation.
        customer = int(self.alice['id'].split(':')[1])
        for label, query, values in changes:
            with self.subTest(reason=label):
                self.fixture.set_balance(self.alice['id'], 10)
                self.sql('UPDATE auction_participant SET isEligible=1 WHERE eventId=? AND customerId=?', self.event, customer)
                self.results()
                self.due(expired=label == 'expired')
                if query:
                    self.sql(query, *values, self.event, customer)
                backend.tick()
                self.assertEqual(self.decision()[-1][0], 'cancelled')
                self.assertEqual(self.sql('SELECT COUNT(*) FROM auction_adjustment_batch WHERE eventId=?', self.event), [(0,)])
                if label != 'expired':
                    self.next_round()
        self.fixture.set_balance(self.alice['id'], 10)
        self.results()
        self.due()
        self.sql('UPDATE customer SET isActive=0 WHERE customerId=?', customer)
        backend.tick()
        self.assertEqual(self.decision()[-1][0], 'cancelled')

    @patch('gruk.auction.sql_patron.random', return_value=0)
    def test_sold_winner_excluded_but_vanished_leader_qualifies(self, _):
        self.results(winner=self.alice)
        self.assertEqual(self.decision(), [])
        self.next_round()
        self.results('unobtainium', winner=self.alice)
        self.assertEqual(self.decision()[0][0], 'scheduled')
        self.assertEqual(self.sql('SELECT outcome,charge FROM auction_round WHERE eventId=? ORDER BY roundId', self.event),
                         [('sold', 5), ('vanished', 0)])

    def test_host_test_is_self_only_retry_safe_and_waits_for_nonwinning_round(self):
        self.settings(patron_enabled=False, patron_chance=0)
        self.core.presence(self.admin)
        command = self.core.payload('patron_test', actor_id=self.alice['id'], amount=500)
        self.core.assert_error('forbidden', backend.perform_action, self.alice, command)
        first = backend.perform_action(self.admin, command)
        repeated = backend.perform_action(self.admin, command)
        self.assertEqual({key: value for key, value in repeated.items() if key != 'state'},
                         {key: value for key, value in first.items() if key != 'state'})
        self.results(winner=self.admin)
        self.assertEqual(self.decision(self.admin), [])
        self.next_round()
        self.fixture.restart_backend()
        self.results()
        self.assertEqual(self.decision(self.admin)[0][0:2], ('scheduled', 55))
        self.assertEqual(self.decision(), [])
        self.due()
        backend.tick()
        self.assertEqual(self.decision(self.admin)[0], ('granted', 55, 95, 150, 2, True))
        backend.perform_action(self.admin, command)
        self.assertEqual(self.sql('SELECT queuedTest FROM auction_patron_history WHERE eventId=?', self.event), [(False,)])

    def test_disabled_chance_and_higher_balances_do_not_use_stale_pity(self):
        self.sql('INSERT INTO auction_patron_history(eventId,customerId,misses) VALUES (?,?,2)',
                 self.event, int(self.alice['id'].split(':')[1]))
        self.settings(patron_chance=0)
        self.results()
        self.assertEqual(self.decision(), [])
        self.next_round()
        self.fixture.set_balance(self.alice['id'], 21)
        self.settings(patron_chance=100)
        with patch('gruk.auction.sql_patron.random', return_value=1):
            self.results()
        self.assertEqual(self.decision()[0][0], 'passed')
        self.assertEqual(self.sql('SELECT misses FROM auction_patron_history WHERE eventId=?', self.event), [(0,)])

    def test_host_test_cannot_overflow_or_pay_a_demoted_host(self):
        for demoted in (False, True):
            with self.subTest(demoted=demoted):
                self.core.presence(self.admin)
                backend.perform_action(self.admin, self.core.payload('patron_test'))
                self.results()
                self.due()
                if demoted:
                    self.sql('UPDATE customer SET isAdmin=0 WHERE customerId=?', int(self.admin['id'].split(':')[1]))
                else:
                    self.fixture.set_balance(self.admin['id'], 1000000)
                backend.tick()
                self.assertEqual(self.decision(self.admin)[-1][0], 'cancelled')
                self.next_round()

    def test_pity_guarantee_includes_twenty_but_not_twenty_one_ears(self):
        for balance in (20, 21):
            with self.subTest(balance=balance):
                self.fixture.set_balance(self.alice['id'], balance)
                self.sql('UPDATE auction_patron_history SET misses=0,lastGrantedNumber=NULL,queuedTest=0 WHERE eventId=?', self.event)
                with patch('gruk.auction.sql_patron.random', return_value=1):
                    for index in range(3):
                        self.results()
                        expected = 'scheduled' if balance == 20 and index == 2 else 'passed'
                        self.assertEqual(self.decision()[-1][0], expected)
                        self.next_round()

    def test_planned_large_gift_survives_setting_changes_without_reroll(self):
        self.settings(patron_max=400)
        with patch('gruk.auction.sql_patron.random', return_value=0), \
                patch('gruk.auction.sql_patron.gift_amount', return_value=400) as choose:
            self.results()
            self.assertEqual(self.decision()[0][1], 400)
            self.settings(patron_max=80)
            for _ in range(3):
                backend.get_room_state(self.alice)
                backend.tick()
            self.due()
            backend.tick()
            choose.assert_called_once_with(55, 400)
        self.assertEqual(self.decision()[0][:4], ('granted', 400, 10, 410))

    def test_unjoined_host_test_does_not_create_participation(self):
        self.sql('DELETE FROM auction_participant WHERE eventId=? AND customerId=?', self.event, int(self.admin['id'].split(':')[1]))
        before = self.core.snapshot()
        self.core.assert_error('not_joined', backend.perform_action, self.admin, self.core.payload('patron_test'))
        self.assertEqual(self.core.snapshot(), before)
