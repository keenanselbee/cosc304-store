"""Account-backed auction entrance and atmospheric room; no bidding yet."""

import secrets

from flask import Blueprint, abort, current_app, g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.exceptions import HTTPException
from gruk.security.auth import current_user, renew_session
from gruk.security.names import validate_name
from gruk.security.registration import RegistrationError, register_customer
from gruk.security.guests import choices, register_guest, GuestNameTaken
from gruk.routes.validate_login import authenticate
from gruk.database.auction import participant, join_event, showcase_items
from gruk.security.limits import require_limit
from gruk.presentation import html_page

bp = Blueprint("auction", __name__)

_COUNT_OPTIONS = {
    "dozens": ("Good work! What's your name?", 40, 60),
    "hundreds": ("Glorious! What's your name?", 200, 400),
    "lost-count": ("Gruk impressed!! What's your name?", 400, 1000),
}

_HOST_WELCOME = "Gruk knows Gruk. No questions. Come around back."


def prepare_shop_visit():
    """A new shop document permits another attempt; accepted identity survives reload."""
    session["auction_stage"] = "accepted" if participant() else "idle"
    session.pop("auction_count", None)
    if "auction_csrf" not in session:
        session["auction_csrf"] = secrets.token_urlsafe(32)


@bp.app_context_processor
def auction_context():
    guest = participant()
    user = current_user()
    return {"auction_unlocked": bool(guest), "auction_guest": guest,
            "auction_host": bool(user and user['is_admin']),
            "auction_csrf": session.get("auction_csrf", "")}


def state_reply(stage, speech, **extra):
    session["auction_stage"] = stage
    if stage == "rejected":
        session.pop("auction_count", None)
    return jsonify(stage=stage, speech=speech, **extra)


def accept_entry(count):
    guest = join_event(count)
    session.pop('auction_count', None)
    speech = (_HOST_WELCOME if current_user()['is_admin'] else
              f"Hmm. {guest['name']}. You look a trustable sort. Come around back.")
    return state_reply('accepted', speech,
                       name=guest['name'], starting_ears=guest['starting_ears'],
                       class_demo_bonus=guest['class_demo_bonus'], balance=guest['balance'],
                       csrf=session.get('auction_csrf'), enter=True)


@bp.errorhandler(Exception)
def entry_error(error):
    if isinstance(error, HTTPException):
        if request.is_json:
            return jsonify(error=error.description), error.code
        return error
    current_app.logger.exception('Auction request failed')
    if request.is_json:
        return jsonify(error='Auction access is temporarily unavailable. Please try again.',
                       csrf=session.get('auction_csrf')), 503
    return 'Auction access is temporarily unavailable. Please try again.', 503


@bp.post("/auction/entry")
def entry():
    token = request.headers.get("X-CSRF-Token", "")
    expected = session.get("auction_csrf", "")
    if not expected or not secrets.compare_digest(token.encode('utf-8'), expected.encode('utf-8')):
        return jsonify(error="Your visit has expired. Reload the shop and try again."), 403
    require_limit('entry')
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Send a valid dialogue choice."), 400
    action = data.get("action")
    stage = session.get("auction_stage", "idle")
    if stage == "rejected":
        return jsonify(error="The shop is closed. Reload to try again."), 409
    if action == 'suggest' and stage == 'name' and not current_user():
        return jsonify(choices=choices())
    if action == "start":
        guest = participant()
        if guest:
            guest = join_event(guest['elf_count'])
            speech = _HOST_WELCOME if current_user()['is_admin'] else "Gruk remembers you. Come around back."
            return state_reply("accepted", speech,
                               name=guest["name"], starting_ears=guest.get("starting_ears"),
                               class_demo_bonus=guest['class_demo_bonus'], balance=guest['balance'],
                               enter=True)
        session.pop("auction_count", None)
        return state_reply("elf", "You not an elf, are you?")
    if action == "elf" and stage == "elf":
        if data.get("answer") == "yes":
            return state_reply("rejected", "An elf? Shop closed. Gruk suddenly very busy.")
        if data.get("answer") == "no":
            return state_reply("count", "How many elves have you killed?")
    if action == "count" and stage == "count":
        if data.get("answer") == "none":
            return state_reply("rejected", "None? Gruk thinks you in wrong shop.")
        if data.get("answer") == "few":
            return state_reply("rejected", "Not worth Gruk time.")
        answer = data.get("answer")
        if isinstance(answer, str) and answer in _COUNT_OPTIONS:
            session["auction_count"] = answer
            if current_user():
                return accept_entry(answer)
            return state_reply("name", _COUNT_OPTIONS[answer][0], choices=choices())
    if action == "name" and stage == "name":
        count = session.get("auction_count")
        if count not in _COUNT_OPTIONS:
            return jsonify(error="Reload the shop and answer Gruk's questions again."), 409
        if not current_user():
            mode = data.get('mode', 'register')
            if mode not in ('register', 'login', 'guest'):
                return jsonify(error='Choose sign in or create account.'), 400
            require_limit('login' if mode == 'login' else 'register')
            try:
                if mode == 'guest':
                    row = register_guest(data.get('choice'))
                elif mode == 'register':
                    row = register_customer(data.get('name'), data.get('password'))
                else:
                    row = authenticate(data.get('name'), data.get('password'))
                    if not row:
                        return jsonify(stage='name', speech='Gruk cannot find that login.',
                                       field_error='Invalid username or password.'), 422
                renew_session(row, preserve_entrance=True)
                session['auction_csrf'] = secrets.token_urlsafe(32)
            except GuestNameTaken as exc:
                # Return browser-bound replacements in this already rate-limited
                # response. The person must confirm a new name before signup.
                try:
                    fresh = choices()
                except RegistrationError:
                    fresh = []  # Keep manual rolling available if generation exhausts its bound.
                return jsonify(stage='name', speech='Gruk needs a fresh name.',
                               field_error='That name was just taken. Please confirm a fresh name.' if fresh else str(exc),
                               code='quick_name_taken', choices=fresh, preferred_race=exc.race), 422
            except RegistrationError as exc:
                if exc.prohibited:
                    return state_reply('rejected', 'Gruk will not have that name in his shop. Out.')
                return jsonify(stage='name', speech='Gruk needs your account details.', field_error=str(exc)), 422
        return accept_entry(count)
    return jsonify(error="That choice is no longer available. Talk to Gruk again."), 409


@bp.get("/auction")
def auction_page():
    admin = bool(current_user() and current_user()['is_admin'])
    if 'item' in request.args and not admin:
        abort(403, description='Item previews require administrator access.')
    if not participant():
        return redirect(url_for("listprod.list_products", gruk="auction"))
    if current_app.config.get('AUCTION_BACKEND') == 'sql':
        g.auction_visit = current_app.extensions['auction_backend'].visit_state(
            dict(id=f'customer:{current_user()["id"]}'))
    items = showcase_items(include_manual=current_app.config.get('AUCTION_BACKEND') == 'sql')
    selected = next((item for item in items if item['slug'] == request.args.get('item')),
                    items[0] if items else None)
    return html_page("Gruk's Auction House", render_template("auction.html",
                     auction_item=selected, auction_items=items, auction_admin=admin), auction=True)


@bp.after_request
def no_cache(response):
    response.headers["Cache-Control"] = "no-store"
    return response
