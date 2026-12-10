"""One class-demo allowance per customer/event, preserved through every room reset."""
import json


def available(cursor, event):
    row = cursor.execute('SELECT settings,presentationState FROM auction_room WHERE eventId=?', event).fetchone()
    return bool(row and (json.loads(row[0] or '{}').get('demo_mode') or
                         json.loads(row[1] or '{}').get('class_demo_queued')))


def grant(cursor, event, *, customer=None, now=None):
    # Caller has already checked mode. A single conditional UPDATE is the
    # duplicate/concurrency boundary shared by entrance and scheduler writers.
    if customer is None and now is None:
        raise ValueError('Choose one customer or present customers at a supplied time')
    selection = 'p.customerId=?' if customer is not None else '''EXISTS
        (SELECT 1 FROM auction_presence a WHERE a.eventId=p.eventId
            AND a.customerId=p.customerId AND a.expiresAt>?)'''
    # Store the total bonus, adding only what is missing. Older 2x allowances
    # receive one extra base allowance; spending and winnings are never reset.
    cursor.execute(f'''UPDATE p SET balance=p.balance+(2*p.startingEars-p.classDemoBonus),
            classDemoBonus=2*p.startingEars
        OUTPUT inserted.customerId
        FROM auction_participant p JOIN customer c ON c.customerId=p.customerId
        WHERE p.eventId=? AND p.classDemoBonus<2*p.startingEars AND p.isEligible=1
            AND c.isAdmin=0 AND c.isActive=1
            AND p.balance<=1000000-(2*p.startingEars-p.classDemoBonus)
            AND {selection}''', event, customer if customer is not None else now)
    return bool(cursor.fetchall())
