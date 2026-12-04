"""Production scheduler entry point, separate from all web workers."""
import argparse
import logging
import signal
from threading import Event

import pyodbc
from gruk.auction import health, sql_backend
from gruk.deployment import check_production


def transient(error):
    state = str(error.args[0]) if isinstance(error, pyodbc.Error) and error.args else ''
    return state.startswith('08') or state in ('40001', 'HYT00', 'HYT01')


def run(stop):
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
        stop.wait(delay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('run', 'health'))
    args = parser.parse_args()
    if args.action == 'health':
        health.require_healthy()
        return
    check_production(scheduler=True)
    stop = Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stop.set())
    run(stop)


if __name__ == '__main__':
    main()
