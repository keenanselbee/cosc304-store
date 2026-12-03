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
    """Lock room/round/participant; recheck DB UTC/funds/rules; save accepted receipt."""
    _pending()


def settle_round(round_id, operation_id):
    """One transaction: final outcome + balance charge; repeat returns same result."""
    _pending()


def advance_round(generation, round_id, operation_id):
    """Guard sleep/pause/pending actions; snapshot item/rules and start full window."""
    _pending()


def adjust_auction_balances(actor, data):
    """Capture recipients, then atomically apply queued batch after settlement."""
    _pending()


def tick():
    """Recover due transitions/NPC actions using DB UTC and unique operation IDs."""
    _pending()


def get_winnings(actor):
    """At most 100 own outcomes, including labelled vanished receipts."""
    _pending()


def owned_image(actor, round_id):
    """Join authenticated ownership with saved sold item artwork, else not_owned."""
    _pending()
