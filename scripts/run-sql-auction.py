"""run the basic sql auction locally; keep all data on shutdown"""
import argparse
import os
from pathlib import Path
import signal
import sys
from threading import Thread


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=5081)
    args = parser.parse_args()
    if os.getenv('APP_ENV', 'development') != 'development':
        raise RuntimeError('The basic SQL launcher is for local development')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from gruk.database.connection import get_connection
    from gruk.database.setup import VERSION
    connection = get_connection()
    try:
        version = connection.execute('SELECT MAX(version) FROM schema_version').fetchone()[0]
        if version != VERSION:
            raise RuntimeError(f'Run the reviewed database setup first; schema version {VERSION} is required')
    finally:
        connection.close()
    os.environ.update(AUCTION_BACKEND='sql', GRUK_SQL_LAUNCHER='1')
    from app import app
    from gruk.auction.runtime import start_scheduler
    from werkzeug.serving import make_server
    server = make_server(args.host, args.port, app, threaded=True)
    server.daemon_threads = False
    stop, worker = start_scheduler(app)

    def shutdown(*_):
        Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    try:
        print(f'Basic SQL auction at http://{args.host}:{args.port}; balances and winnings are saved.', flush=True)
        server.serve_forever()
    finally:
        server.server_close()
        stop.set()
        worker.join(timeout=10)
        if worker.is_alive():
            raise RuntimeError('The scheduler did not stop cleanly')


if __name__ == '__main__':
    main()
