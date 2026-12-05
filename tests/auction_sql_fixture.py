"""Committed disposable SQL fixtures shared by the backend acceptance checks."""
from contextlib import contextmanager
import importlib
import json
import os
import re
from unittest.mock import patch

from gruk.auction import sql_backend
import test_auction_sql as core_checks


class SqlFixture:
    def __init__(self, database):
        if not re.fullmatch(r'test_run_[0-9a-f]{32}', database) or database != os.getenv('DB_NAME'):
            raise ValueError('Use the disposable SQL test runner')
        # Reuse the same committed setup/cleanup and timing helpers as the core
        # integration suite; no Python room state is copied into this fixture.
        self.core = core_checks.SqlAuctionTests()
        self.core.setUp()
        self.actors = dict(admin=self.core.admin, alice=self.core.alice, bob=self.core.bob)

    def close(self):
        self.core.cleanup()

    def open_round(self, slug='normal'):
        self.core.open_round({'normal': 'thundergrumble', 'vanished': 'unobtainium'}[slug])
        return sql_backend.get_room_state(self.actors['alice'])

    def expire_bidding(self):
        self.core.close_bidding()

    def drain_result(self):
        self.core.finish_result()

    def snapshot(self):
        sql, event = self.core.sql, self.core.event
        return dict(balances={f'customer:{customer}': balance for customer, balance in sql(
            'SELECT customerId,balance FROM auction_participant WHERE eventId=?', event)},
            bids=sql('SELECT * FROM auction_bid WHERE eventId=? ORDER BY bidId', event),
            results=[json.loads(row[0]) for row in sql('''SELECT resultSnapshot FROM auction_round
                WHERE eventId=? AND outcome IS NOT NULL ORDER BY roundId''', event)],
            adjustments=sql("SELECT * FROM auction_adjustment_batch WHERE eventId=? AND status='applied' ORDER BY batchId", event),
            generation=sql('SELECT generation FROM auction_room WHERE eventId=?', event)[0][0],
            active_round_count=sql('SELECT COUNT(*) FROM auction_round WHERE eventId=? AND isCurrent=1', event)[0][0],
            records=self.core.snapshot())

    def set_balance(self, actor_id, ears):
        if actor_id not in [actor['id'] for actor in self.actors.values()]:
            raise ValueError('Not a fixture actor')
        self.core.sql('UPDATE auction_participant SET balance=? WHERE eventId=? AND customerId=?',
                      ears, self.core.event, int(actor_id.split(':')[1]))

    def restart_backend(self):
        importlib.reload(sql_backend)

    def fail_after_balance_write(self):
        return self.fail_statement('UPDATE auction_participant SET balance=', after=True)

    @contextmanager
    def fail_statement(self, prefix, *, after=False):
        connect = sql_backend.get_connection

        class Cursor:
            def __init__(self, cursor):
                self.cursor = cursor

            def execute(self, query, *args):
                matched = query.lstrip().startswith(prefix)
                if matched and not after:
                    raise RuntimeError('Injected SQL statement failure')
                result = self.cursor.execute(query, *args)
                if matched and after:
                    raise RuntimeError('Injected failure after actual SQL write')
                return self if result is self.cursor else result

            def __iter__(self):
                return iter(self.cursor)

            def __getattr__(self, name):
                return getattr(self.cursor, name)

        class Connection:
            def __init__(self):
                self.connection = connect()

            def cursor(self):
                return Cursor(self.connection.cursor())

            def __getattr__(self, name):
                return getattr(self.connection, name)

        with patch.object(sql_backend, 'get_connection', side_effect=Connection):
            yield


def create_fixture(database_name):
    return SqlFixture(database_name)
