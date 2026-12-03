"""Authenticated HTTP adapter. The rehearsal never writes auction SQL balances."""
from collections import OrderedDict
from hashlib import sha256
from math import ceil
from threading import Lock
from time import monotonic

from flask import Blueprint, abort, current_app, jsonify, request, send_from_directory, session, url_for
from werkzeug.exceptions import HTTPException

from gruk.auction.contracts import AuctionError
from gruk.database.auction import HOST_STARTING_EARS, participant
from gruk.database.auction_catalogue import STATIC
from gruk.security.auth import current_user
from gruk.security.config import csrf_token, require_csrf
from gruk.security.limits import visitor_id

bp = Blueprint('auction_live', __name__, url_prefix='/auction/live')


class ActionGuard:
    """Bounded rehearsal limits. SQL global limits are part of the SQL handoff."""
    def __init__(self):
        self.buckets, self.lock = OrderedDict(), Lock()

    def consume(self, action, visitor, network):
        now = monotonic()
        individual, shared = {'bid': (30, 4000), 'presence': (240, 24000),
                              'admin': (60, 600)}[action]
        with self.lock:
            updates = []
            for key, maximum in (((action, 'browser', visitor), individual),
                                 ((action, 'network', network), shared)):
                hits, expiry = self.buckets.get(key, (0, now + 60))
                if expiry <= now:
                    hits, expiry = 0, now + 60
                if hits >= maximum:
                    raise AuctionError('throttled', 'Please wait before trying again.', 429,
                                       max(1, ceil(expiry - now)))
                updates.append((key, (hits + 1, expiry)))
            for key, value in updates:
                self.buckets[key] = value
                self.buckets.move_to_end(key)
            while len(self.buckets) > 4096:
                self.buckets.popitem(last=False)


def enabled():
    return (not current_app.config['PRODUCTION']
            and current_app.config.get('AUCTION_BACKEND') == 'rehearsal'
            and 'auction_backend' in current_app.extensions)


@bp.app_context_processor
def live_context():
    live = enabled()
    user = current_user() if live else None
    return dict(auction_live=live, auction_live_config=dict(
        csrf=csrf_token() if live else '', state_url=url_for('auction_live.state'),
        action_url=url_for('auction_live.action'), presence_url=url_for('auction_live.presence'),
        winnings_url=url_for('auction_live.winnings'),
        actor_id=f'customer:{user["id"]}' if user else None,
        is_admin=bool(user and user['is_admin'])))


def access():
    if not enabled():
        abort(404)
    if current_app.extensions.get('auction_scheduler_failed'):
        raise AuctionError('unavailable', 'The rehearsal scheduler stopped. Restart the rehearsal.', 503)
    user = current_user()
    if not user:
        raise AuctionError('unauthenticated', 'Sign in again to use the auction.', 401)
    guest = participant()
    if guest is None and user['is_admin']:
        # Store-page host controls do not require entering or keeping the room awake.
        guest = dict(balance=HOST_STARTING_EARS, starting_ears=HOST_STARTING_EARS)
    if not guest:
        raise AuctionError('not_joined', 'Speak to Gruk before entering the auction.', 403)
    actor = dict(id=f'customer:{user["id"]}', name=user['username'], is_admin=user['is_admin'],
                 balance=guest['balance'], starting_ears=guest['starting_ears'])
    return current_app.extensions['auction_backend'], actor


def body():
    require_csrf()
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AuctionError('invalid_input', 'Send an auction action as JSON.', 400)
    return data


def limit(kind):
    guard = current_app.extensions.get('auction_action_guard')
    if guard is None:
        # Created during app setup in normal use; this supports small test apps.
        guard = current_app.extensions.setdefault('auction_action_guard', ActionGuard())
    guard.consume(kind, visitor_id(), request.remote_addr or 'unknown')


@bp.errorhandler(Exception)
def error_response(error):
    if isinstance(error, AuctionError):
        response = jsonify(error=str(error), code=error.code, retry_after=error.retry_after)
        response.status_code = error.status
        if error.retry_after:
            response.headers['Retry-After'] = str(error.retry_after)
        return response
    if isinstance(error, HTTPException):
        return jsonify(error=error.description, code='http_error'), error.code
    current_app.logger.exception('Auction API unavailable')
    return jsonify(error='The auction is temporarily unavailable.', code='unavailable'), 503


@bp.after_request
def private_response(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


@bp.get('/state')
def state():
    backend, actor = access()
    return jsonify(backend.get_room_state(actor))


@bp.post('/presence')
def presence():
    data = body()
    limit('presence')
    backend, actor = access()
    # Rotated on login/logout; one departing tab cannot remove a different session.
    identity = sha256(session['csrf_token'].encode()).hexdigest()
    return jsonify(backend.update_presence(actor, data, identity))


@bp.post('/action')
def action():
    data = body()
    kind = 'bid' if data.get('action') == 'bid' else 'admin'
    limit(kind)
    backend, actor = access()
    if kind == 'admin' and not actor['is_admin']:
        raise AuctionError('forbidden', 'Administrator access is required.', 403)
    return jsonify(backend.perform_action(actor, data))


@bp.get('/winnings')
def winnings():
    backend, actor = access()
    rows = backend.get_winnings(actor)
    for row in rows:
        row['download_url'] = (url_for('auction_live.download', round_id=row['round_id'])
                               if row['outcome'] == 'sold' else None)
    return jsonify(simulation=True, winnings=rows)


@bp.get('/winnings/<int:round_id>/image')
def download(round_id):
    backend, actor = access()
    item = backend.owned_image(actor, round_id)
    return send_from_directory(STATIC, item['image'], as_attachment=True,
                               download_name=f'rehearsal-{item["slug"]}.png')
