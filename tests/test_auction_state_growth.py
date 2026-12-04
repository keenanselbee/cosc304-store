"""Saved host history must not grow the ordinary state-poll query/row budget."""
import unittest
from unittest.mock import patch
from uuid import uuid4

from gruk.auction import sql_backend as backend
import test_auction_sql as core_checks


class StateHistoryGrowthTests(unittest.TestCase):
    def setUp(self):
        self.core = core_checks.SqlAuctionTests()
        self.core.setUp()
        self.addCleanup(self.core.cleanup)

    def test_tenfold_adjustment_history_keeps_100_customer_poll_budget_bounded(self):
        core = self.core
        for _ in range(98):
            core.extra_participant()
        core.sql('UPDATE auction_room SET paused=1 WHERE eventId=?', core.event)
        for seat, actor in enumerate(core.actors):
            customer = int(actor['id'].split(':')[1])
            core.sql('UPDATE auction_participant SET seat=? WHERE eventId=? AND customerId=?',
                     -1 if actor['is_admin'] else seat + 7, core.event, customer)
            core.sql('''INSERT INTO auction_presence(eventId,customerId,sessionHash,tabId,expiresAt)
                VALUES (?, ?, ?, 'history-growth-tab', DATEADD(hour,1,SYSUTCDATETIME()))''',
                     core.event, customer, 'a' * 64)
        token = backend.get_room_state(core.admin)['admin']['balance_preview']['customers']['token']

        def grow(count):
            for _ in range(count):
                backend.adjust_auction_balances(core.admin, dict(action='adjust_balances', generation=1,
                    request_id=uuid4().hex, mode='grant', scope='customers', amount=1,
                    reason='History growth fixture', recipient_token=token))

        def measure(actor):
            budget = dict(calls=0, rows=0)
            connect = backend.get_connection

            class Cursor:
                def __init__(self, cursor):
                    self.cursor = cursor

                def execute(self, *args):
                    budget['calls'] += 1
                    self.cursor.execute(*args)
                    return self

                def fetchone(self):
                    row = self.cursor.fetchone()
                    budget['rows'] += row is not None
                    return row

                def fetchall(self):
                    rows = self.cursor.fetchall()
                    budget['rows'] += len(rows)
                    return rows

                def __iter__(self):
                    for row in self.cursor:
                        budget['rows'] += 1
                        yield row

                def __getattr__(self, name):
                    return getattr(self.cursor, name)

            class Connection:
                def __init__(self):
                    self.connection = connect()

                def cursor(self):
                    return Cursor(self.connection.cursor())

                def __getattr__(self, name):
                    return getattr(self.connection, name)

            with patch.object(backend, 'get_connection', side_effect=Connection):
                state = backend.get_room_state(actor)
            self.assertEqual(sum(row['kind'] == 'customer' for row in state['roster']), 100)
            if actor['is_admin']:
                self.assertEqual(len(state['admin']['pending_actions']), 30)
            else:
                self.assertNotIn('admin', state)
            return budget

        grow(30)
        before = [measure(actor) for actor in (core.alice, core.admin)]
        grow(270)
        after = [measure(actor) for actor in (core.alice, core.admin)]
        self.assertEqual(core.sql('SELECT COUNT(*) FROM auction_adjustment_batch WHERE eventId=?', core.event)[0][0], 300)
        self.assertEqual(core.sql('SELECT COUNT(*) FROM auction_adjustment_row WHERE eventId=?', core.event)[0][0], 30000)
        for initial, final in zip(before, after):
            self.assertGreater(initial['calls'], 0)
            self.assertGreater(initial['rows'], 100)
            self.assertLessEqual(final['calls'], initial['calls'] * 1.1)
            self.assertLessEqual(final['rows'], initial['rows'] * 1.1)
        print('History growth: 30 -> 300 saved grants, 100 customers; poll budgets', before, after)
