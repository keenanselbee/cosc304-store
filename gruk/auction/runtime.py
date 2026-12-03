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
        raise ValueError('SQL auction functions are not implemented; no fallback is permitted')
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

    thread = Thread(target=run, name='auction-rehearsal', daemon=True)
    thread.start()
    return stop, thread
