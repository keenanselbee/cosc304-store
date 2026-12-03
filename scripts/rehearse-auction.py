"""Serve a shared simulated auction against newly created disposable account SQL.

No reset or migration is ever run against DB_NAME from the environment. Shutdown
drops only the generated rehearsal database, after stopping HTTP and scheduling.
"""
import argparse
import os
from pathlib import Path
import signal
import sys
from threading import Thread
from uuid import uuid4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=5080)
    args = parser.parse_args()
    if os.getenv('APP_ENV', 'development') != 'development':
        raise RuntimeError('Auction rehearsal is only available in development')
    if not os.getenv('GRUK_PASSWORD'):
        raise RuntimeError('Supply the private GRUK_PASSWORD for this disposable rehearsal')
    database = 'rehearsal_' + uuid4().hex
    os.environ.update(DB_NAME=database, AUCTION_BACKEND='rehearsal', GRUK_REHEARSAL_LAUNCHER='1')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from gruk.database.connection import get_connection
    from gruk.database.setup import setup_database
    from werkzeug.serving import make_server
    from gruk.auction.runtime import start_scheduler

    server = stop = worker = None
    try:
        def cancel_setup(*_):
            raise KeyboardInterrupt('Rehearsal startup cancelled; cleaning disposable data')

        signal.signal(signal.SIGTERM, cancel_setup)
        signal.signal(signal.SIGINT, cancel_setup)
        setup_database(database)
        from app import app
        server = make_server(args.host, args.port, app, threaded=True)
        server.daemon_threads = False  # server_close waits for in-flight account reads.
        stop, worker = start_scheduler(app)

        def shutdown(*_):
            # BaseServer.shutdown must run outside serve_forever's thread.
            Thread(target=server.shutdown, daemon=True).start()

        signal.signal(signal.SIGTERM, shutdown)
        signal.signal(signal.SIGINT, shutdown)
        print(f'Development rehearsal at port {args.port}; simulated auction; disposable accounts.', flush=True)
        print(f'Disposable database: {database}', flush=True)
        print('Use the private Gruk login, or register separate customer accounts. Ctrl+C stops and cleans up.', flush=True)
        server.serve_forever()
    finally:
        if server:
            server.server_close()
        if stop:
            stop.set()
            worker.join(timeout=5)
            if worker.is_alive():
                raise RuntimeError('Scheduler did not stop; disposable database retained for diagnosis')
        connection = get_connection('master', autocommit=True)
        try:
            if connection.execute('SELECT DB_ID(?)', database).fetchone()[0] is not None:
                connection.execute(f'ALTER DATABASE [{database}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE')
                connection.execute(f'DROP DATABASE [{database}]')
        finally:
            connection.close()
        print('Disposable rehearsal database removed.', flush=True)


if __name__ == '__main__':
    main()
