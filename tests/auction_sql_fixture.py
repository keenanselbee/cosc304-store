"""Committed disposable SQL fixtures shared by the backend acceptance checks."""
from contextlib import contextmanager
import importlib
import json
import os
import re
from unittest.mock import patch

from gruk.auction import sql_backend
import unittest
from uuid import uuid4
from gruk.auction import sql_backend as backend
from gruk.auction.contracts import AuctionError
from gruk.database.connection import get_connection


class SqlAuctionCase(unittest.TestCase):
    def sql(self, query, *parameters):
        connection = get_connection()
        try:
            cursor = connection.cursor().execute(query, *parameters)
            rows = [tuple(row) for row in cursor.fetchall()] if cursor.description else []
            connection.commit()
            return rows
        finally:
            connection.close()

    def setUp(self):
        if not re.fullmatch(r'test_run_[0-9a-f]{32}', os.getenv('DB_NAME', '')):
            self.skipTest('use scripts/test.py with a disposable database')
        self.original = self.sql('SELECT eventId FROM auction_event WHERE isOpen=1')[0][0]
        self.sql('UPDATE auction_event SET isOpen=0 WHERE eventId=?', self.original)
        self.event = self.sql("INSERT INTO auction_event(eventName,isOpen) OUTPUT INSERTED.eventId VALUES ('sql test',1)")[0][0]
        self.sql('INSERT INTO auction_room(eventId) VALUES (?)', self.event)
        self.sql('''INSERT INTO auction_npc_participant(eventId,npcId,name,seat)
            SELECT ?,npcId,name,seat FROM auction_npc_participant WHERE eventId=?''', self.event, self.original)
        self.sql('''INSERT INTO auction_event_item(eventId,itemId,position,isEnabled)
            SELECT ?,itemId,position,isEnabled FROM auction_event_item WHERE eventId=?''', self.event, self.original)
        self.actors = []
        for index in range(3):
            name = 'sql' + uuid4().hex[:16]
            customer = self.sql('''INSERT INTO customer(userid,isAdmin,isActive)
                OUTPUT INSERTED.customerId VALUES (?,?,1)''', name, index == 2)[0][0]
            self.sql('''INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance)
                VALUES (?,?,'hundreds',100,100)''', self.event, customer)
            self.actors.append(dict(id=f'customer:{customer}', name=name, is_admin=index == 2))
        self.alice, self.bob, self.admin = self.actors
        self.addCleanup(self.cleanup)

    def cleanup(self):
        self.sql('''DELETE j FROM auction_deed_render j JOIN auction_award a ON a.awardId=j.awardId
            WHERE a.eventId=?''', self.event)
        for table in ('auction_patron_decision', 'auction_patron_history', 'auction_scheduler_state', 'auction_npc_cap', 'auction_npc_round', 'auction_adjustment_row', 'auction_adjustment_batch', 'auction_host_operation', 'auction_award', 'auction_request_receipt', 'auction_bid', 'auction_round', 'auction_npc_participant', 'auction_presence',
                      'auction_participant', 'auction_room', 'auction_event_item', 'auction_event'):
            self.sql(f'DELETE FROM {table} WHERE eventId=?', self.event)
        for actor in self.actors:
            self.sql('DELETE FROM customer WHERE customerId=?', int(actor['id'].split(':')[1]))
        self.sql('UPDATE auction_event SET isOpen=1 WHERE eventId=?', self.original)

    def payload(self, action, **values):
        state = backend.get_room_state(self.alice)
        return dict(action=action, generation=state['generation'],
                    finale_seen=(state.get('completed_finale') or {}).get('cue_id'), request_id=uuid4().hex, **values)

    def presence(self, actor, tab='test-tab-123', visible=True, session='a' * 64):
        state = backend.get_room_state(actor)
        return backend.update_presence(actor, dict(tab_id=tab, visible=visible,
            generation=state['generation'], finale_seen=(state.get('completed_finale') or {}).get('cue_id')), session)

    def expire_phase(self):
        self.sql('UPDATE auction_room SET deadline=DATEADD(second,-1,SYSUTCDATETIME()) WHERE eventId=?', self.event)

    def open_round(self, slug='thundergrumble'):
        position = self.sql('''SELECT q.position FROM auction_event_item q JOIN auction_item i ON i.itemId=q.itemId
            WHERE q.eventId=? AND i.slug=?''', self.event, slug)[0][0]
        self.sql('UPDATE auction_room SET lineupPosition=? WHERE eventId=?', position, self.event)
        self.presence(self.alice)
        self.presence(self.bob)
        backend.tick()
        for _ in range(2):
            if backend.get_room_state(self.alice)['phase'] == 'bidding':
                break
            self.expire_phase()
            backend.tick()
        state = backend.get_room_state(self.alice)
        self.assertEqual(state['phase'], 'bidding')
        self.assertFalse(state['simulation'])
        return state['round']['id']

    def close_bidding(self):
        self.sql('''UPDATE auction_round SET bidStartedAt=DATEADD(second,-30,SYSUTCDATETIME()),
            bidDeadline=DATEADD(second,-1,SYSUTCDATETIME()) WHERE eventId=? AND isCurrent=1''', self.event)
        self.expire_phase()

    def bid(self, actor, amount, round_id):
        return backend.place_bid(actor, self.payload('bid', round_id=round_id, amount=amount))

    def assert_error(self, code, function, *args):
        with self.assertRaises(AuctionError) as caught:
            function(*args)
        self.assertEqual(caught.exception.code, code)

    def snapshot(self):
        return [self.sql(f'SELECT * FROM {table} WHERE eventId=?', self.event) for table in
                ('auction_patron_decision', 'auction_patron_history', 'auction_npc_cap', 'auction_npc_round', 'auction_adjustment_row', 'auction_adjustment_batch', 'auction_host_operation', 'auction_award', 'auction_room', 'auction_round', 'auction_bid', 'auction_participant', 'auction_npc_participant',
                 'auction_presence', 'auction_request_receipt')]

    def empty_room(self):
        self.sql('DELETE FROM auction_presence WHERE eventId=?', self.event)
        backend.tick()

    def expire_grace(self):
        self.sql('UPDATE auction_room SET emptyDeadline=DATEADD(second,-1,SYSUTCDATETIME()) WHERE eventId=?', self.event)

    def finish_result(self):
        for _ in range(2):
            if backend.get_room_state(self.alice)['phase'] not in ('celebration', 'results'):
                break
            self.expire_phase()
            backend.tick()

    def adjustment_payload(self, *, mode='grant', scope='customers', include_admin=False, amount=20):
        preview = backend.get_room_state(self.admin)['admin']['balance_preview']
        return self.payload('adjust_balances', mode=mode, scope=scope, include_admin=include_admin,
                            amount=amount, reason='Class demo adjustment',
                            recipient_token=preview[scope + ('_admin' if include_admin else '')]['token'])

    def extra_participant(self):
        name = 'late' + uuid4().hex[:16]
        customer = self.sql('INSERT INTO customer(userid,isAdmin,isActive) OUTPUT INSERTED.customerId VALUES (?,0,1)', name)[0][0]
        self.sql("INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance) VALUES (?,?,'dozens',50,50)",
                 self.event, customer)
        actor = dict(id=f'customer:{customer}', name=name, is_admin=False)
        self.actors.append(actor)
        return actor


class SqlFixture:
    def __init__(self, database):
        if not re.fullmatch(r'test_run_[0-9a-f]{32}', database) or database != os.getenv('DB_NAME'):
            raise ValueError('Use the disposable SQL test runner')
        # Shared setup and clocks operate on committed disposable SQL data.
        self.core = SqlAuctionCase()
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
