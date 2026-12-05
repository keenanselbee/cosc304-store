"""SQL auction selection and the basic local test server's scheduler."""
import os
from threading import Event, Thread


def configure_auction(app):
    mode = os.getenv('AUCTION_BACKEND', 'showcase')
    if mode not in ('showcase', 'sql'):
        raise ValueError('AUCTION_BACKEND must be showcase or sql')
    if mode == 'sql':
        if app.config['PRODUCTION']:
            if os.getenv('DB_USER') != 'gruk_app':
                raise ValueError('Production SQL auction requires the restricted gruk_app login')
            from gruk.auction.deed_queue import revision
            revision()  # Hash preserved render sources once, before serving requests.
        elif os.getenv('GRUK_SQL_LAUNCHER') != '1':
            raise ValueError('Use python scripts/run-sql-auction.py for the basic local SQL auction')
        from gruk.auction import sql_backend
        app.extensions['auction_backend'] = sql_backend
    app.config['AUCTION_BACKEND'] = mode


def start_scheduler(app):
    if app.config['PRODUCTION']:
        raise ValueError('Run the production scheduler as its own supervised process')
    backend = app.extensions['auction_backend']
    stop = Event()

    def run():
        while not stop.wait(0.25):
            try:
                backend.tick()
            except Exception:
                app.logger.exception('Auction scheduler stopped; room held for recovery')
                app.extensions['auction_scheduler_failed'] = True
                # The basic test server fails closed; production uses its supervisor.
                stop.set()

    thread = Thread(target=run, name='auction-scheduler', daemon=True)
    thread.start()
    return stop, thread
