"""Private patron decisions and credits, under the event's room write lock."""
from datetime import timedelta, timezone
import json
from random import random

from gruk.auction.contracts import AuctionError, MAX_BALANCE, patron_probability
from gruk.auction.patron import gift_amount, PITY_BALANCE


def ensure_history(cursor, event, customer):
    cursor.execute('''IF NOT EXISTS (SELECT 1 FROM auction_patron_history WHERE eventId=? AND customerId=?)
        INSERT INTO auction_patron_history(eventId,customerId) VALUES (?,?)''', event, customer, event, customer)


def queue_test(cursor, room, user):
    if user['balance'] is None:
        raise AuctionError('not_joined', 'Enter the auction once before requesting a patron test.', 403)
    ensure_history(cursor, room['eventId'], user['customerId'])
    cursor.execute('UPDATE auction_patron_history SET queuedTest=1 WHERE eventId=? AND customerId=?',
                   room['eventId'], user['customerId'])


def plan(cursor, room, lot, now, deadline):
    """Called only in the atomic celebration -> results transition.

    Saved settled rounds supply the completed count: room resets and gifts cannot
    change it. The phase change, decisions and pity misses commit together.
    """
    event, round_id = room['eventId'], lot['roundId']
    rules = json.loads(lot['settingsSnapshot'])
    number = cursor.execute('SELECT COUNT(*) FROM auction_round WHERE eventId=? AND outcome IS NOT NULL', event).fetchone()[0]
    people = list(cursor.execute('''SELECT p.customerId,p.balance,h.misses,h.lastGrantedNumber,h.queuedTest,c.isAdmin
        FROM auction_participant p JOIN customer c ON c.customerId=p.customerId
        LEFT JOIN auction_patron_history h ON h.eventId=p.eventId AND h.customerId=p.customerId
        WHERE p.eventId=? AND p.isEligible=1 AND c.isActive=1 AND EXISTS (
            SELECT 1 FROM auction_presence live WHERE live.eventId=p.eventId
            AND live.customerId=p.customerId AND live.expiresAt>?)''', event, now))
    for customer, balance, misses, last, queued, admin in people:
        if lot['outcome'] == 'sold' and lot['leaderId'] == customer:
            continue  # A host test waits until a non-winning round.
        test = bool(queued and admin)
        if misses and balance > PITY_BALANCE:
            cursor.execute('UPDATE auction_patron_history SET misses=0 WHERE eventId=? AND customerId=?', event, customer)
            misses = 0
        if not test and (not rules['patron_enabled'] or not rules['patron_chance']
                or balance >= rules['patron_threshold']
                or last is not None and number - last < rules['patron_cooldown']):
            continue
        ensure_history(cursor, event, customer)
        selected = test or (misses or 0) >= 2 or random() < patron_probability(balance, rules)
        amount = gift_amount(rules['patron_min'], rules['patron_max']) if selected else None
        starts = now + timedelta(milliseconds=rules['result_seconds'] * 500) if selected else None
        cursor.execute('''INSERT INTO auction_patron_decision
            (eventId,roundId,customerId,completedNumber,status,isTest,amount,plannedAt,startsAt,endsAt)
            VALUES (?,?,?,?,?,?,?,?,?,?)''', event, round_id, customer, number,
            'scheduled' if selected else 'passed', test, amount, now, starts, deadline)
        if test:
            cursor.execute('UPDATE auction_patron_history SET queuedTest=0 WHERE eventId=? AND customerId=?', event, customer)
        elif not selected and balance <= PITY_BALANCE:
            cursor.execute('UPDATE auction_patron_history SET misses=misses+1 WHERE eventId=? AND customerId=?', event, customer)


def deliver(cursor, room, lot, now):
    """A missed window cancels; no reload or retry chooses another gift."""
    event, round_id = room['eventId'], lot['roundId']
    rules = json.loads(lot['settingsSnapshot'])
    decisions = list(cursor.execute('''SELECT customerId,completedNumber,amount,endsAt,isTest
        FROM auction_patron_decision WHERE eventId=? AND roundId=? AND status='scheduled' AND startsAt<=?
        ORDER BY customerId''', event, round_id, now))
    for customer, number, amount, deadline, test in decisions:
        person = cursor.execute('''SELECT p.balance,p.isEligible,c.isActive,c.isAdmin,
            CASE WHEN EXISTS (SELECT 1 FROM auction_presence live WHERE live.eventId=p.eventId
                AND live.customerId=p.customerId AND live.expiresAt>?) THEN 1 ELSE 0 END
            FROM auction_participant p JOIN customer c WITH (HOLDLOCK) ON c.customerId=p.customerId
            WHERE p.eventId=? AND p.customerId=?''', now, event, customer).fetchone()
        if (now >= deadline or not person or not all((person[1], person[2], person[4]))
                or test and not person[3] or not test and person[0] >= rules['patron_threshold']
                or person[0] + amount > MAX_BALANCE):
            cursor.execute("UPDATE auction_patron_decision SET status='cancelled' WHERE eventId=? AND roundId=? AND customerId=?",
                           event, round_id, customer)
            continue
        before, after = person[0], person[0] + amount
        batch = cursor.execute('''INSERT INTO auction_adjustment_batch
            (eventId,roundId,source,operationKey,mode,amount,reason,status,acceptedAt,appliedAt)
            OUTPUT INSERTED.batchId VALUES (?,?,'patron',?,'patron',?,'A private patron gift','applied',?,?)''',
            event, round_id, f'{round_id}:{customer}', amount, now, now).fetchone()[0]
        cursor.execute('''UPDATE auction_participant SET balance=?
            WHERE eventId=? AND customerId=? AND balance=? AND isEligible=1''', after, event, customer, before)
        if cursor.rowcount != 1:
            raise AuctionError('unavailable', 'The patron credit needs recovery.', 503)
        cursor.execute('''INSERT INTO auction_adjustment_row(eventId,batchId,customerId,beforeBalance,afterBalance)
            VALUES (?,?,?,?,?)''', event, batch, customer, before, after)
        cursor.execute('''UPDATE auction_patron_decision SET status='granted',grantedAt=?,
            beforeBalance=?,afterBalance=?,batchId=? WHERE eventId=? AND roundId=? AND customerId=?''',
            now, before, after, batch, event, round_id, customer)
        cursor.execute('''UPDATE auction_patron_history SET misses=0,lastGrantedNumber=?
            WHERE eventId=? AND customerId=?''', number, event, customer)
    return bool(decisions)


def view(cursor, event, round_id, customer):
    row = cursor.execute('''SELECT status,amount,startsAt,endsAt,isTest,beforeBalance,afterBalance,grantedAt
        FROM auction_patron_decision WHERE eventId=? AND roundId=? AND customerId=? AND status<>'passed' ''',
        event, round_id, customer).fetchone()
    if not row:
        return None
    milliseconds = lambda value: int(value.replace(tzinfo=timezone.utc).timestamp() * 1000) if value else None
    return dict(id=f'sql:{event}:{round_id}:patron:{customer}', status=row[0], amount=row[1],
                starts_at=milliseconds(row[2]), ends_at=milliseconds(row[3]), test=bool(row[4]),
                before=row[5], after=row[6], granted_at=milliseconds(row[7]))
