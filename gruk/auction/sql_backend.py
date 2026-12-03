"""Keenan's SQL handoff. Deliberately no queries, schema changes, or fallback.

Implement the same signatures/results as RehearsalRoom using the transaction
requirements in docs/architecture.md. Authentication supplies actor; never trust
customer/role/starting funds from JSON. Clock values in responses are UTC epoch ms.
"""
from gruk.auction.contracts import AuctionError


def _pending():
    raise AuctionError('sql_not_implemented', 'Live SQL auction implementation is not installed.', 503)


def get_room_state(actor):
    """Consistent room snapshot + private balance; bounded SELECTs, no mutations."""
    _pending()


def update_presence(actor, data, session_id):
    """Upsert bounded tab lease; serialize first arrival/wake against room state."""
    _pending()


def perform_action(actor, data):
    """Dispatch bid/admin action; bind idempotency key to actor and exact payload."""
    _pending()


def place_bid(actor, data):
    """Lock/recheck DB UTC, funds and rules; atomically save bid, receipt and extension.

    Human bids: min(hard_deadline, max(bid_deadline, now + response_seconds)).
    NPCs, rejected bids and accepted retries never extend; bidding start stays fixed.
    """
    _pending()


def settle_round(round_id, operation_id):
    """Commit outcome, charge and eligible WebP job; retries return the same award.

    Save only a lightweight unique job record here. A separate renderer performs
    all image work after commit; failed exports never change the financial result.
    See the planned production deed queue/cache in docs/architecture.md.
    """
    _pending()


def advance_round(generation, round_id, operation_id):
    """Guard transitions; snapshot rules and persist bidding start/base/hard deadlines."""
    _pending()


def adjust_auction_balances(actor, data):
    """Capture recipients, then atomically apply queued batch after settlement."""
    _pending()


def tick():
    """Recover transitions/NPCs and publish shared dialogue using unique cue IDs.

    Persist each item's shuffled idle pool/cursor across room resets. Consume only
    when a turn fits the deadline with humans present; snapshot cue text and times.
    """
    _pending()


def get_winnings(actor):
    """At most 100 own outcomes, including labelled vanished receipts."""
    _pending()


def owned_image(actor, round_id):
    """Join authenticated ownership with saved sold item artwork, else not_owned."""
    _pending()


def owned_deed(actor, round_id):
    """Authorize saved sold ownership, including cache hits; return snapshot or 404.

    PNG job creation follows this lookup and must be idempotent. Neither this
    read nor rendering may charge again or change the saved award.
    """
    _pending()
