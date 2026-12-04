"""Explicit backend selection and a single supervised rehearsal scheduler."""
import os
from threading import Event, Thread

from gruk.auction.rehearsal import RehearsalRoom
from gruk.database.auction_catalogue import load_catalogue


def configure_auction(app):
    mode = os.getenv('AUCTION_BACKEND', 'showcase')
    if mode not in ('showcase', 'rehearsal', 'sql'):
        raise ValueError('AUCTION_BACKEND must be showcase, rehearsal, or sql')
    if mode == 'rehearsal' and app.config['PRODUCTION']:
        raise ValueError('The simulated auction is prohibited in production')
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
    if mode == 'rehearsal':
        # Only the dedicated single-process launcher may start a shared simulation.
        if os.getenv('GRUK_REHEARSAL_LAUNCHER') != '1':
            raise ValueError('Use python scripts/rehearse-auction.py for a single shared rehearsal')
        items = load_catalogue()
        for index, item in enumerate(items):
            item.update(id=index + 1, height=item['display_height'])
        app.extensions['auction_backend'] = RehearsalRoom(items)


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
                # Do not spin or advance after an unexpected simulator failure.
                stop.set()

    thread = Thread(target=run, name='auction-scheduler', daemon=True)
    thread.start()
    return stop, thread
