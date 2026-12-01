"""Auction entrance and atmospheric room; no bidding or participant writes."""

import re
import secrets
import unicodedata
from uuid import uuid4

from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for
from gruk.security.limits import require_limit
from gruk.presentation import html_page

bp = Blueprint("auction", __name__)

_COUNT_OPTIONS = {
    "dozens": ("Good work! What's your name?", 40, 60),
    "hundreds": ("Amazing! What's your name?", 200, 400),
    "lost-count": ("Gruk impressed! What's your name?", 400, 1000),
}

# Local best-effort moderation: explicit variants and compounds, never fuzzy matching.
_BLOCKED_WORDS = {
    "fuck", "fucker", "fucking", "motherfucker", "shit", "bitch", "cunt",
    "asshole", "bastard", "dick", "cock", "pussy", "whore", "slut",
    "nigger", "nigga", "faggot", "fag", "kike", "spic", "chink", "tranny",
    "retard", "retarded", "nazi", "hitler",
    "fuk", "fukk", "fuq", "phuck", "phuk", "fack", "feck",
    "fuker", "fuking", "fuqer", "fuqing", "phucker", "phucking",
    "facker", "facking", "fecker", "fecking",
    "shyt", "shite", "bitches", "bitching", "biatch", "biyatch", "bytch",
    "arsehole", "azzhole", "douchebag", "dipshit", "bullshit", "wanker",
}
_EMBEDDED_BLOCKS = {"fuck", "asshole", "nigger", "nigga", "faggot", "hitler"}
# Short stems stay out of unrestricted substring checks (Hancock, Cassidy, Fukuda).
# Their recognizable insult compounds can still be caught inside a longer handle.
_COMPOUND_ROOTS = {
    "fuck", "fuk", "fukk", "fuq", "phuck", "phuk", "fack", "feck",
    "shit", "shyt", "shite", "dick", "cock", "bitch", "biatch", "bytch",
    "ass", "arse", "azz", "cunt",
}
_COMPOUND_ENDINGS = {"face", "head", "hole", "bag", "wad", "wit", "hat", "wipe", "brain", "breath", "lord"}


def _stretched_pattern(word):
    # Allow added repeated letters, but never erase required ones: "ass" != "as".
    return ''.join(re.escape(run.group()) + '+' for run in re.finditer(r'(.)\1*', word))


def _alternatives(words):
    return '(?:' + '|'.join(_stretched_pattern(word) for word in sorted(words)) + ')'


_WORD_PATTERN = re.compile(_alternatives(_BLOCKED_WORDS) + r'(?:s+)?')
_EMBEDDED_PATTERN = re.compile(_alternatives(_EMBEDDED_BLOCKS) + '|' +
                               _alternatives(_COMPOUND_ROOTS) + _alternatives(_COMPOUND_ENDINGS))
_LOOKALIKES = str.maketrans({
    "0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t",
    "@": "a", "$": "s", "!": "i", "|": "i",
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x",
    "у": "y", "і": "i", "ј": "j", "ӏ": "l",
})


def prepare_shop_visit():
    """A new shop document permits another attempt; accepted identity survives reload."""
    session["auction_stage"] = "accepted" if session.get("auction_guest") else "idle"
    session.pop("auction_count", None)
    if "auction_csrf" not in session:
        session["auction_csrf"] = secrets.token_urlsafe(32)


@bp.app_context_processor
def auction_context():
    guest = session.get("auction_guest")
    return {"auction_unlocked": bool(guest), "auction_guest": guest,
            "auction_csrf": session.get("auction_csrf", "")}


def prohibited_name(name):
    normalized = unicodedata.normalize("NFKD", name).casefold()
    normalized = "".join(c for c in normalized if unicodedata.category(c) not in ("Mn", "Cf"))
    # Check ordinary numeric handle decorations as well as leetspeak substitutions.
    for candidate in {normalized, re.sub(r'^\d+|\d+$', '', normalized.strip())}:
        tokens = re.findall(r"[a-z]+", candidate.translate(_LOOKALIKES))
        compact = "".join(tokens)
        if any(_WORD_PATTERN.fullmatch(word) for word in tokens + [compact]):
            return True
        if _EMBEDDED_PATTERN.search(compact):
            return True
    return False


def validate_name(raw):
    """Return (normalized name, field error, prohibited). Do not echo rejected names."""
    if not isinstance(raw, str) or len(raw) > 128:
        return None, "Use a name between 2 and 24 characters.", False
    name = " ".join(unicodedata.normalize("NFKC", raw).split())
    if prohibited_name(name):
        return None, None, True
    if not 2 <= len(name) <= 24:
        return None, "Use a name between 2 and 24 characters.", False
    if not all(c.isalpha() or c.isdecimal() or c in " '-" for c in name):
        return None, "Use letters, numbers, spaces, apostrophes or hyphens.", False
    if not any(c.isalpha() for c in name):
        return None, "Include at least one letter in your name.", False
    return name, None, False


def state_reply(stage, speech, **extra):
    session["auction_stage"] = stage
    if stage == "rejected":
        session.pop("auction_count", None)
    return jsonify(stage=stage, speech=speech, **extra)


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
    if action == "start":
        guest = session.get("auction_guest")
        if guest:
            return state_reply("accepted", "Gruk remembers you. Come around back.",
                               name=guest["name"], starting_ears=guest.get("starting_ears"))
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
            return state_reply("name", _COUNT_OPTIONS[answer][0])
    if action == "name" and stage == "name":
        count = session.get("auction_count")
        if count not in _COUNT_OPTIONS:
            return jsonify(error="Reload the shop and answer Gruk's questions again."), 409
        name, error, prohibited = validate_name(data.get("name"))
        if prohibited:
            return state_reply("rejected", "Gruk will not have that name in his shop. Out.")
        if error:
            return jsonify(stage="name", speech="Gruk needs a proper name.", field_error=error), 422
        _, minimum, maximum = _COUNT_OPTIONS[count]
        starting_ears = minimum + secrets.randbelow(maximum - minimum + 1)
        guest = {"id": uuid4().hex, "name": name, "elf_count": count,
                 "starting_ears": starting_ears}
        session["auction_guest"] = guest
        session.pop("auction_count", None)
        return state_reply("accepted", "Hmm. You look a trustable sort. Come around back.",
                           name=name, starting_ears=starting_ears)
    return jsonify(error="That choice is no longer available. Talk to Gruk again."), 409


@bp.get("/auction")
def auction_page():
    if not session.get("auction_guest"):
        return redirect(url_for("listprod.list_products", gruk="auction", _anchor="gruk-quote"))
    return html_page("Gruk's Auction House", render_template("auction.html"), auction=True)


@bp.after_request
def no_cache(response):
    response.headers["Cache-Control"] = "no-store"
    return response
