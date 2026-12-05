"""Production scheduler entry point, separate from all web workers."""
import argparse
import logging
import multiprocessing
import signal
import time
from threading import Event

import pyodbc
from gruk.auction import health, sql_backend
from gruk.deployment import check_production


def transient(error):
    state = str(error.args[0]) if isinstance(error, pyodbc.Error) and error.args else ''
    return state.startswith('08') or state in ('40001', 'HYT00', 'HYT01')


STALL_SECONDS = 30


def run(stop, completed=lambda: None):
    delay = .25
    while not stop.is_set():
        try:
            sql_backend.tick()
            delay = .25
        except Exception as error:
            try:
                health.failed()
            except Exception:
                pass  # An expired heartbeat also closes mutations if SQL is down.
            if not transient(error):
                logging.error('Auction scheduler stopped: %s', type(error).__name__)
                raise RuntimeError('Auction scheduler needs recovery') from None
            delay = min(5, delay * 2)
            logging.warning('Auction SQL temporarily unavailable; retrying in %.2fs', delay)
        # A handled SQL outage is progress, but never a healthy SQL heartbeat.
        completed()
        stop.wait(delay)


def worker(progress):
    stop = Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stop.set())
    try:
        check_production(scheduler=True)
        run(stop, lambda: progress.send(time.monotonic()))
    finally:
        progress.close()


def supervise(stop, *, target=worker, stall_seconds=STALL_SECONDS):
    # Spawn a fresh interpreter: no inherited SQL connections, and a native
    # driver/GIL hang in the child cannot prevent the parent checking its clock.
    context = multiprocessing.get_context('spawn')
    progress, sender = context.Pipe(duplex=False)
    child = context.Process(target=target, args=(sender,), name='auction-scheduler')
    child.start()
    sender.close()
    last_completed = time.monotonic()
    try:
        while not stop.is_set():
            if progress.poll(.25):
                try:
                    last_completed = progress.recv()
                except EOFError:
                    raise RuntimeError('Auction scheduler worker exited') from None
            if not child.is_alive():
                raise RuntimeError('Auction scheduler worker exited')
            if time.monotonic() - last_completed >= stall_seconds:
                raise RuntimeError('Auction scheduler worker stalled')
    finally:
        # Exactly one child; Docker owns restarting the service after a failure.
        # A stopped or wedged native call may ignore SIGTERM, so bound cleanup.
        if child.is_alive():
            child.terminate()
        child.join(5)
        if child.is_alive():
            child.kill()
            child.join()
        progress.close()
        child.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('run', 'health'))
    args = parser.parse_args()
    if args.action == 'health':
        health.require_healthy()
        return
    stop = Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stop.set())
    supervise(stop)


if __name__ == '__main__':
    main()
