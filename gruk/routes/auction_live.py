"""Authenticated HTTP adapter. The rehearsal never writes auction SQL balances."""
from collections import OrderedDict
from hashlib import sha256
from io import BytesIO
from math import ceil
from threading import Lock
from time import monotonic

from flask import Blueprint, abort, current_app, jsonify, render_template, request, send_file, send_from_directory, session, url_for
from werkzeug.exceptions import HTTPException

from gruk.auction.contracts import AuctionError
from gruk.auction.deeds import deed_details, render_deed
from gruk.auction.links import award_url
from gruk.auction.audio import voice_durations
from gruk.database.auction import HOST_STARTING_EARS, participant
from gruk.database.auction_catalogue import STATIC, load_catalogue
from gruk.presentation import html_page
from gruk.security.auth import clear_identity, current_user
from gruk.security.config import csrf_token, require_csrf
from gruk.security.limits import visitor_id
from gruk.security.limits import require_limit

bp = Blueprint('auction_live', __name__, url_prefix='/auction/live')


class ActionGuard:
    """Bounded rehearsal limits. SQL global limits are part of the SQL handoff."""
    def __init__(self):
        self.buckets, self.lock = OrderedDict(), Lock()

    def consume(self, action, visitor, network):
        now = monotonic()
        individual, shared = {'bid': (30, 4000), 'presence': (240, 24000),
                              'admin': (60, 600), 'deed': (12, 1200), 'deed_preview': (60, 6000)}[action]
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
    return (current_app.config.get('AUCTION_BACKEND') in ('rehearsal', 'sql')
            and (not current_app.config['PRODUCTION'] or current_app.config['AUCTION_BACKEND'] == 'sql')
            and 'auction_backend' in current_app.extensions)


@bp.app_context_processor
def live_context():
    live = enabled()
    user = current_user() if live else None
    loot_notice = None
    if user:
        backend = current_app.extensions['auction_backend']
        actor_id = f'customer:{user["id"]}'
        loot_notice = backend.get_loot_notice(dict(id=actor_id))
    simulation = current_app.config.get('AUCTION_BACKEND') == 'rehearsal'
    return dict(auction_live=live, auction_simulation=simulation, loot_notice=loot_notice,
        background_deeds=live and current_app.config['PRODUCTION'], auction_live_config=dict(
        simulation=simulation,
        csrf=csrf_token() if live else '', state_url=url_for('auction_live.state'),
        action_url=url_for('auction_live.action'), presence_url=url_for('auction_live.presence'),
        winnings_url=url_for('auction_live.winnings'),
        awards_url=url_for('auction_live.awards'),
        voice_durations=voice_durations() if live else {},
        actor_id=f'customer:{user["id"]}' if user else None,
        is_admin=bool(user and user['is_admin'])))


def access(*, ownership_read=False, state_read=False):
    if not enabled():
        abort(404)
    if current_app.extensions.get('auction_scheduler_failed'):
        raise AuctionError('unavailable', 'The auction scheduler stopped. Restart the auction server.', 503)
    if state_read and current_app.config['AUCTION_BACKEND'] == 'sql':
        customer, version = session.get('customer_id'), session.get('auth_version')
        if type(customer) is not int or not 1 <= customer <= 2147483647 or type(version) is not int or version < 1:
            raise AuctionError('unauthenticated', 'Sign in again to use the auction.', 401)
        # The signed session supplies identity only. SQL person() checks the
        # active account, auth version and current role in the state transaction,
        # avoiding a duplicate connection/auth query for every one-second poll.
        return current_app.extensions['auction_backend'], dict(id=f'customer:{customer}', auth_version=version)
    user = current_user()
    if not user:
        raise AuctionError('unauthenticated', 'Sign in again to use the auction.', 401)
    if current_app.config['AUCTION_BACKEND'] == 'sql':
        # SQL person() checks enrollment/eligibility in the operation's transaction.
        # Repeating the entrance lookup here adds a connection to every poll and
        # supplies no authority: the backend never trusts the submitted balance.
        return current_app.extensions['auction_backend'], dict(
            id=f'customer:{user["id"]}', name=user['username'], is_admin=user['is_admin'])
    guest = participant()
    if guest is None and user['is_admin']:
        # Store-page host controls do not require entering or keeping the room awake.
        guest = dict(balance=HOST_STARTING_EARS, starting_ears=HOST_STARTING_EARS)
    if not guest:
        raise AuctionError('not_joined', 'Speak to Gruk before entering the auction.', 403)
    actor = dict(id=f'customer:{user["id"]}', name=user['username'], is_admin=user['is_admin'],
                 balance=guest['balance'], starting_ears=guest['starting_ears'], race=user.get('race'))
    return current_app.extensions['auction_backend'], actor


def body():
    require_csrf()
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AuctionError('invalid_input', 'Send an auction action as JSON.', 400)
    return data


def limit(kind):
    if current_app.config['PRODUCTION']:
        require_limit('auction_' + kind)
        return
    guard = current_app.extensions.get('auction_action_guard')
    if guard is None:
        # Created during app setup in normal use; this supports small test apps.
        guard = current_app.extensions.setdefault('auction_action_guard', ActionGuard())
    guard.consume(kind, visitor_id(), request.remote_addr or 'unknown')


@bp.errorhandler(Exception)
def error_response(error):
    if isinstance(error, AuctionError):
        if error.code == 'unauthenticated':
            clear_identity()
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
    backend, actor = access(state_read=True)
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
@bp.get('/awards', endpoint='awards')
def winnings():
    backend, actor = access(ownership_read=True)
    rows = backend.get_winnings(actor)
    for row in rows:
        row['deed_url'] = (award_url(row, 'deed')
                           if row['outcome'] == 'sold' and row.get('deed_id') else None)
        row['image_url'] = (award_url(row, 'download')
                               if row['outcome'] == 'sold' else None)
        row['download_url'] = None  # Retained response key; only deeds offer downloads.
    return jsonify(simulation=current_app.config['AUCTION_BACKEND'] == 'rehearsal', winnings=rows)


def owned_result(backend, actor, round_id, award_id, *, require_deed):
    if award_id is not None:
        if current_app.config['AUCTION_BACKEND'] != 'sql':
            raise AuctionError('not_owned', 'No owned SQL award exists here.', 404)
        return backend.owned_award(actor, award_id, require_deed=require_deed)
    return backend.owned_deed(actor, round_id) if require_deed else dict(item=backend.owned_image(actor, round_id))


@bp.get('/winnings/<int:round_id>/image')
@bp.get('/awards/<int:award_id>/image', endpoint='award_download')
def download(round_id=None, award_id=None):
    backend, actor = access(ownership_read=True)
    item = owned_result(backend, actor, round_id, award_id, require_deed=False)['item']
    return send_from_directory(STATIC, item['image'], as_attachment=False,
                               download_name=f'{item["slug"]}.png')


@bp.get('/winnings/<int:round_id>/deed')
@bp.get('/awards/<int:award_id>/deed', endpoint='award_deed')
def deed(round_id=None, award_id=None):
    backend, actor = access(ownership_read=True)
    result = owned_result(backend, actor, round_id, award_id, require_deed=True)
    return html_page('Your auction deed', render_template('auction-deed.html',
        deed=deed_details(result), sample=False,
        image_url=award_url(result, 'deed_display'),
        download_url=award_url(result, 'deed_png') + '?download=1'))


@bp.get('/winnings/<int:round_id>/deed.png')
@bp.get('/awards/<int:award_id>/deed.png', endpoint='award_deed_png')
def deed_png(round_id=None, award_id=None):
    limit('deed')
    backend, actor = access(ownership_read=True)
    result = owned_result(backend, actor, round_id, award_id, require_deed=True)
    return send_file(deed_image(result), mimetype='image/png',
                     as_attachment=request.args.get('download') == '1',
                     download_name=f'{result["deed_id"]}-{result["item"]["slug"]}-deed.png', max_age=0)


@bp.get('/winnings/<int:round_id>/deed.webp')
@bp.get('/awards/<int:award_id>/deed.webp', endpoint='award_deed_preview')
def deed_preview(round_id=None, award_id=None):
    limit('deed_preview')
    backend, actor = access(ownership_read=True)
    result = owned_result(backend, actor, round_id, award_id, require_deed=True)
    return send_file(deed_image(result, variant='preview'), mimetype='image/webp',
                     as_attachment=False, max_age=0)


@bp.get('/winnings/<int:round_id>/deed-full.webp')
@bp.get('/awards/<int:award_id>/deed-full.webp', endpoint='award_deed_display')
def deed_display(round_id=None, award_id=None):
    limit('deed')
    backend, actor = access(ownership_read=True)
    result = owned_result(backend, actor, round_id, award_id, require_deed=True)
    return send_file(deed_image(result, variant='display'), mimetype='image/webp',
                     as_attachment=False, max_age=0)


@bp.get('/deeds/sample.webp')
@bp.get('/deeds/sample.png')
@bp.get('/deeds/sample')
def sample_deed():
    backend, actor = access()
    if not actor['is_admin']:
        raise AuctionError('forbidden', 'Administrator access is required.', 403)
    from gruk.auction.deed_queue import sample_result
    result = sample_result()
    if request.path.endswith(('.png', '.webp')):
        limit('deed')
        webp = request.path.endswith('.webp')
        return send_file(deed_image(result, variant='display' if webp else 'png', sample=True),
                         mimetype='image/webp' if webp else 'image/png',
                         as_attachment=not webp and request.args.get('download') == '1',
                         download_name='sample-thundergrumble-deed.' + ('webp' if webp else 'png'), max_age=0)
    base_url = url_for('auction_live.sample_deed')
    return html_page('Thundergrumble deed preview', render_template('auction-deed.html',
        deed=deed_details(result), sample=True, image_url=base_url + '.webp',
        download_url=base_url + '.png?download=1'))


def deed_image(result, *, variant='png', sample=False):
    if current_app.config['PRODUCTION'] and current_app.config['AUCTION_BACKEND'] == 'sql':
        from gruk.auction.deed_queue import image
        return image(result, variant=variant, sample=sample)
    return BytesIO(render_deed(result, variant=variant))
