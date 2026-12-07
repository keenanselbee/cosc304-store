"""Session isolation and transaction semantics, including real unixODBC reuse."""
import os
import re
import json
import subprocess
import sys
import textwrap
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event, Lock
from unittest.mock import Mock, patch

from gruk.database.connection import get_connection, close_connection


class CheckoutAdmissionTests(unittest.TestCase):
    def test_checkout_bounds_driver_and_reset_work_not_connection_lifetime(self):
        ready, release, lock = Event(), Event(), Lock()
        active = maximum = 0
        def connect(**kwargs):
            nonlocal active, maximum
            with lock:
                active += 1
                maximum = max(maximum, active)
                if active == 4:
                    ready.set()
            connection = Mock()
            calls = 0
            def reset(*args):
                nonlocal calls, active
                calls += 1
                if calls == 1:
                    if not release.wait(2):
                        raise RuntimeError('Test did not release reset')
                else:
                    with lock:
                        active -= 1
            connection.set_attr.side_effect = reset
            return connection
        with patch('gruk.database.connection.pyodbc.connect', side_effect=connect), \
                ThreadPoolExecutor(max_workers=8) as workers:
            futures = [workers.submit(get_connection) for _ in range(8)]
            try:
                self.assertTrue(ready.wait(1))
            finally:
                release.set()
            connections = [future.result(timeout=2) for future in futures]
        self.assertEqual(maximum, 4)
        self.assertEqual(len(connections), 8)
        # All eight handles can remain checked out for independent SQL work.
        for connection in connections:
            connection.close.assert_not_called()
            connection.close()

    def test_connect_and_reset_failures_release_admission(self):
        for failure in ('connect', 'reset'):
            with self.subTest(failure=failure):
                connection = Mock()
                connect = Mock(return_value=connection)
                if failure == 'connect':
                    connect.side_effect = RuntimeError('Unavailable')
                else:
                    connection.set_attr.side_effect = RuntimeError('Unavailable')
                with patch('gruk.database.connection.pyodbc.connect', connect):
                    for _ in range(4):
                        with self.assertRaisesRegex(RuntimeError, 'Unavailable'):
                            get_connection()
                    connect.side_effect = None
                    connection.set_attr.side_effect = None
                    self.assertIs(get_connection(), connection)
                self.assertEqual(connection.close.call_count, 4 if failure == 'reset' else 0)

    def test_admission_timeout_does_not_open_connection(self):
        with patch('gruk.database.connection._checkout_slots') as slots, \
                patch('gruk.database.connection.pyodbc.connect') as connect:
            slots.acquire.return_value = False
            with self.assertRaisesRegex(TimeoutError, 'checkout unavailable'):
                get_connection()
            connect.assert_not_called()
            slots.release.assert_not_called()


class ConnectionTests(unittest.TestCase):
    def setUp(self):
        self.database = os.getenv('DB_NAME', '')
        if not re.fullmatch(r'test_run_[0-9a-f]{32}', self.database):
            self.skipTest('use scripts/test.py with a disposable database')
        connection = get_connection()
        try:
            connection.execute('CREATE TABLE connection_probe(id int PRIMARY KEY, value int)')
            connection.execute('INSERT INTO connection_probe VALUES(1,10)')
            connection.commit()
        finally:
            connection.close()
        self.addCleanup(self.cleanup)

    def cleanup(self):
        connection = get_connection()
        try:
            connection.execute('DROP TABLE connection_probe')
            connection.commit()
        finally:
            connection.close()

    def test_checkout_clears_session_state_and_rolls_back_unfinished_work(self):
        first = get_connection()
        try:
            session_id = first.execute('SELECT @@SPID').fetchone()[0]
            first.execute('''SET LOCK_TIMEOUT 17; SET XACT_ABORT ON;
                SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;
                SET CONTEXT_INFO 0x01; CREATE TABLE #connection_private(id int);
                EXEC sys.sp_set_session_context N'connection-test', N'private';''')
            first.commit()
            first.execute('UPDATE connection_probe SET value=20 WHERE id=1')
        finally:
            first.close()
        second = get_connection()
        try:
            row = second.execute('''SELECT @@SPID,@@LOCK_TIMEOUT,CONTEXT_INFO(),
                OBJECT_ID('tempdb..#connection_private'),
                CASE WHEN SESSION_CONTEXT(N'connection-test') IS NULL THEN 1 ELSE 0 END,
                (SELECT transaction_isolation_level FROM sys.dm_exec_sessions WHERE session_id=@@SPID),
                (SELECT value FROM connection_probe WHERE id=1),@@OPTIONS & 16384,DB_NAME()''').fetchone()
            if os.getenv('REQUIRE_ODBC_POOL') == '1':
                self.assertEqual(row[0], session_id, 'Built-image check must exercise a reused SQL session')
            self.assertEqual(tuple(row)[1:], (-1, None, None, 1, 2, 10, 0, self.database))
            self.assertFalse(second.autocommit)
            second.execute('UPDATE connection_probe SET value=30 WHERE id=1')
        finally:
            second.close()
        third = get_connection()
        try:
            self.assertEqual(third.execute('SELECT value FROM connection_probe WHERE id=1').fetchone()[0], 10)
            third.execute('UPDATE connection_probe SET value=40 WHERE id=1')
            third.commit()
        finally:
            third.close()
        fourth = get_connection()
        try:
            self.assertEqual(fourth.execute('SELECT value FROM connection_probe WHERE id=1').fetchone()[0], 40)
        finally:
            fourth.close()

    def test_catalogue_and_autocommit_are_explicit_on_each_checkout(self):
        first = get_connection(autocommit=True)
        try:
            self.assertTrue(first.autocommit)
            first.execute('UPDATE connection_probe SET value=50 WHERE id=1')
            first.execute('USE master')
        finally:
            first.close()
        second = get_connection()
        try:
            self.assertFalse(second.autocommit)
            self.assertEqual(tuple(second.execute('SELECT DB_NAME(),value FROM connection_probe WHERE id=1').fetchone()),
                             (self.database, 50))
            second.execute('UPDATE connection_probe SET value=60 WHERE id=1')
        finally:
            second.close()
        third = get_connection(autocommit=True)
        try:
            self.assertEqual(third.execute('SELECT value FROM connection_probe WHERE id=1').fetchone()[0], 50)
        finally:
            third.close()

    def test_failed_reset_never_returns_connection(self):
        connection = Mock()
        connection.set_attr.side_effect = RuntimeError('reset failed')
        with patch('gruk.database.connection.pyodbc.connect', return_value=connection):
            with self.assertRaisesRegex(RuntimeError, 'reset failed'):
                get_connection()
        connection.close.assert_called_once_with()

    def test_cursor_cleanup_precedes_connection_even_when_it_fails(self):
        events = []
        connection, cursor = Mock(), Mock()
        connection.close.side_effect = lambda: events.append('connection')
        cursor.close.side_effect = lambda: events.append('cursor')
        close_connection(connection, cursor)
        self.assertEqual(events, ['cursor', 'connection'])
        events.clear()
        def failed_close():
            events.append('cursor')
            raise RuntimeError('Cursor cleanup failed')
        cursor.close.side_effect = failed_close
        with self.assertRaisesRegex(RuntimeError, 'Cursor cleanup failed'):
            close_connection(connection, cursor)
        self.assertEqual(events, ['cursor', 'connection'])

    def test_pooled_connections_do_not_accumulate_native_memory(self):
        if os.getenv('REQUIRE_ODBC_POOL') != '1' or sys.platform != 'linux':
            self.skipTest('native allocation check requires the pooled Linux image')
        # A fresh process isolates allocator history from other tests. The old
        # unixODBC 2.3.11 image leaked about 29 MiB per 3,000 closed handles.
        result = subprocess.run([sys.executable, '-c', textwrap.dedent('''
            import gc, json
            from pathlib import Path
            from gruk.database.connection import get_connection
            def rss():
                gc.collect()
                return int(next(line.split()[1] for line in
                    Path('/proc/self/status').read_text().splitlines()
                    if line.startswith('VmRSS:')))
            first_session = None
            for index in range(3500):
                connection = get_connection(autocommit=True)
                cursor = connection.cursor()
                try:
                    session = cursor.execute('SELECT @@SPID').fetchone()[0]
                    if first_session is None: first_session = session
                    assert session == first_session, 'Pool did not reuse the session'
                finally:
                    cursor.close()
                    connection.close()
                if index == 499: baseline = rss()
            print(json.dumps({'growth_kib': rss() - baseline}))
        ''')], capture_output=True, text=True, timeout=90, check=True)
        growth = json.loads(result.stdout)['growth_kib']
        self.assertLess(growth, 8 * 1024,
                        'Closed pooled handles accumulated native memory')

    def test_room_poll_counter_and_queue_release_native_memory(self):
        if os.getenv('REQUIRE_ODBC_POOL') != '1' or sys.platform != 'linux':
            self.skipTest('native allocation check requires the pooled Linux image')
        from auction_sql_fixture import SqlFixture
        fixture = SqlFixture(self.database)
        self.addCleanup(fixture.close)
        # Exercise the actual transaction helpers, where a caller can still hold
        # its cursor when the connection returns to the pool. SELECT-only handle
        # checks do not catch this separate statement-handle leak.
        result = subprocess.run([sys.executable, '-c', textwrap.dedent('''
            import gc, json, sys
            from pathlib import Path
            from flask import Flask
            from gruk.auction import sql_backend, deed_queue
            from gruk.security.limits import consume
            actor = json.load(sys.stdin)
            app = Flask('native-memory-check')
            app.config['SECRET_KEY'] = 'disposable-native-memory-check'
            def rss():
                gc.collect()
                return int(next(line.split()[1] for line in
                    Path('/proc/self/status').read_text().splitlines()
                    if line.startswith('VmRSS:')))
            with app.app_context():
                for index in range(2000):
                    sql_backend.get_room_state(actor)
                    assert consume('native-memory', 'one', 100000) == 0
                    with deed_queue.transaction() as cursor:
                        assert cursor.execute('SELECT 1').fetchone()[0] == 1
                    if index == 199: baseline = rss()
            print(json.dumps({'growth_kib': rss() - baseline}))
        ''')], input=json.dumps(fixture.actors['alice']), capture_output=True,
            text=True, timeout=90, check=True)
        self.assertLess(json.loads(result.stdout)['growth_kib'], 8 * 1024,
                        'Auction cursors retained native memory after checkout')
