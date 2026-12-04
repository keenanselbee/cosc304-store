"""Supervisor process failures and transient SQL retry semantics."""
import multiprocessing
import time
import unittest
from threading import Event, Timer
from unittest.mock import patch

import pyodbc
from gruk.auction import scheduler


def frozen(progress):
    # Include startup: a child that never reaches its first loop is bounded too.
    time.sleep(60)


def completes_then_freezes(progress):
    progress.send(time.monotonic())
    time.sleep(60)


def responsive(progress):
    while True:
        progress.send(time.monotonic())
        time.sleep(.05)


def exits(progress):
    progress.close()


class SchedulerTests(unittest.TestCase):
    def test_unresponsive_startup_and_later_hang_exit_without_orphan(self):
        for target in (frozen, completes_then_freezes):
            with self.subTest(target=target.__name__):
                before = {child.pid for child in multiprocessing.active_children()}
                start = time.monotonic()
                with self.assertRaisesRegex(RuntimeError, 'stalled'):
                    scheduler.supervise(Event(), target=target, stall_seconds=1)
                self.assertLess(time.monotonic() - start, 8)
                self.assertEqual({child.pid for child in multiprocessing.active_children()}, before)

    def test_child_exit_fails_supervisor(self):
        with self.assertRaisesRegex(RuntimeError, 'exited'):
            scheduler.supervise(Event(), target=exits, stall_seconds=5)

    def test_progress_keeps_worker_alive_until_clean_shutdown(self):
        stop = Event()
        timer = Timer(2, stop.set)
        timer.start()
        try:
            scheduler.supervise(stop, target=responsive, stall_seconds=1)
        finally:
            timer.cancel()
        self.assertFalse(multiprocessing.active_children())

    def test_transient_sql_errors_report_progress_and_retry_without_healthy_tick(self):
        stop = Event()
        completed = []

        def progress():
            completed.append(True)
            if len(completed) == 3:
                stop.set()

        with patch.object(scheduler.sql_backend, 'tick', side_effect=[
                pyodbc.OperationalError('08S01', 'disconnected'),
                pyodbc.OperationalError('HYT00', 'timeout'), None]) as tick, \
                patch.object(scheduler.health, 'failed', side_effect=RuntimeError('SQL down')) as failed:
            scheduler.run(stop, progress)
        self.assertEqual(tick.call_count, 3)
        self.assertEqual(failed.call_count, 2)
        self.assertEqual(len(completed), 3)

    def test_invalid_state_exits_without_reporting_completed_attempt(self):
        with patch.object(scheduler.sql_backend, 'tick', side_effect=ValueError('invalid state')), \
                patch.object(scheduler.health, 'failed') as failed, \
                patch('gruk.auction.scheduler.time.monotonic') as completed:
            with self.assertRaisesRegex(RuntimeError, 'needs recovery'):
                scheduler.run(Event(), completed)
        failed.assert_called_once()
        completed.assert_not_called()
