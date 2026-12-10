"""Recorded balance batches. Call writers while holding the event room lock."""
from hashlib import sha256

from gruk.auction.contracts import AuctionError, MAX_BALANCE, NPC_RESET_ALLOWANCES, integer


def participants(cursor, event_id):
    rows = cursor.execute('''SELECT p.customerId,NULL AS npcId,c.isAdmin,p.startingEars+p.classDemoBonus
        FROM auction_participant p JOIN customer c ON c.customerId=p.customerId WHERE p.eventId=?
        UNION ALL SELECT NULL,npcId,0,startingEars FROM auction_npc_participant WHERE eventId=? AND npcId<=7''',
        event_id, event_id)
    return [dict(customer_id=customer, npc_id=npc, starting_ears=allowance,
                 id=f'customer:{customer}' if customer is not None else f'npc:{npc}',
                 kind='npc' if npc is not None else 'admin' if admin else 'customer')
            for customer, npc, admin, allowance in rows]


def select_recipients(people, scope, include_admin):
    return sorted((person for person in people if
        (person['kind'] == 'customer' and scope in ('customers', 'all')) or
        (person['kind'] == 'npc' and scope in ('npcs', 'all')) or
        (person['kind'] == 'admin' and include_admin)), key=lambda person: person['id'])


def recipient_token(people):
    # This detects a changed preview; it is not an authorization credential.
    return sha256('\n'.join(f"{p['id']}:{p['kind']}:{p['starting_ears']}" for p in people).encode()).hexdigest()


def preview(cursor, event_id):
    people = participants(cursor, event_id)
    groups = {}
    for scope in ('customers', 'npcs', 'all'):
        for include_admin in (False, True):
            selected = select_recipients(people, scope, include_admin)
            groups[scope + ('_admin' if include_admin else '')] = dict(count=len(selected), token=recipient_token(selected))
    return groups


def queue_adjustment(cursor, room, user, data, now):
    mode, scope = data.get('mode'), data.get('scope')
    include_admin = data.get('include_admin', False)
    if mode not in ('grant', 'reset', 'npc_refill') or scope not in ('customers', 'npcs', 'all'):
        raise AuctionError('invalid_input', 'Choose a balance action and recipient group.', 422)
    if type(include_admin) is not bool:
        raise AuctionError('invalid_input', 'Choose whether to include Gruk.', 422)
    if mode == 'npc_refill' and (scope != 'npcs' or include_admin):
        raise AuctionError('invalid_input', 'Difficulty refills apply only to NPCs.', 422)
    reason = data.get('reason', '')
    if (not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 160
            or any(0xD800 <= ord(c) <= 0xDFFF for c in reason)
            or len(reason.encode('utf-16-le')) > 320 or any(ord(c) < 32 for c in reason)):
        raise AuctionError('invalid_input', 'Supply a short reason for this adjustment.', 422)
    amount = integer(data.get('amount'), 1, 100000, 'Grant') if mode == 'grant' else 0
    recipients = select_recipients(participants(cursor, room['eventId']), scope, include_admin)
    if not recipients:
        raise AuctionError('no_recipients', 'No participants match that selection.', 422)
    if data.get('recipient_token') != recipient_token(recipients):
        raise AuctionError('recipients_changed', 'Participants changed. Review the recipient count and confirm again.')
    allowance = NPC_RESET_ALLOWANCES[room['rules']['difficulty']]
    if mode == 'npc_refill' and not allowance:
        raise AuctionError('invalid_input', 'Select an enabled difficulty before refilling NPCs.', 422)
    operation_id = cursor.execute('''INSERT INTO auction_host_operation
        (eventId,adminCustomerId,requestId,action,status,acceptedAt) OUTPUT INSERTED.operationId
        VALUES (?,?,?,'adjust_balances','queued',?)''',
        room['eventId'], user['customerId'], data['request_id'], now).fetchone()[0]
    batch_id = cursor.execute('''INSERT INTO auction_adjustment_batch
        (eventId,operationId,adminCustomerId,source,operationKey,mode,amount,reason,status,acceptedAt)
        OUTPUT INSERTED.batchId VALUES (?,?,?,'admin',?,?,?,?,'queued',?)''',
        room['eventId'], operation_id, user['customerId'], str(operation_id), mode, amount, reason.strip(), now).fetchone()[0]
    for recipient in recipients:
        target = recipient['starting_ears'] if mode == 'reset' else allowance if mode == 'npc_refill' else None
        cursor.execute('''INSERT INTO auction_adjustment_row(eventId,batchId,customerId,npcId,targetBalance)
            VALUES (?,?,?,?,?)''', room['eventId'], batch_id, recipient['customer_id'], recipient['npc_id'], target)
    return operation_id


def apply_batch(cursor, event_id, operation_id, now):
    batch = cursor.execute('''SELECT batchId,mode,amount FROM auction_adjustment_batch
        WHERE eventId=? AND operationId=? AND status='queued' ''', event_id, operation_id).fetchone()
    if batch is None:
        raise AuctionError('adjustment_failed', 'The queued adjustment needs review.', 503)
    batch_id, mode, amount = batch
    rows = list(cursor.execute('''SELECT r.rowId,r.customerId,r.npcId,r.targetBalance,COALESCE(p.balance,n.balance)
        FROM auction_adjustment_row r LEFT JOIN auction_participant p
            ON p.eventId=r.eventId AND p.customerId=r.customerId
        LEFT JOIN auction_npc_participant n ON n.eventId=r.eventId AND n.npcId=r.npcId
        WHERE r.eventId=? AND r.batchId=? ORDER BY r.rowId''', event_id, batch_id))
    if not rows:
        raise AuctionError('adjustment_failed', 'The adjustment has no saved recipients.', 503)
    updates = []
    for row_id, customer, npc, target, before in rows:
        after = before + amount if mode == 'grant' else target
        if after is None or not 0 <= after <= MAX_BALANCE:
            error = 'The adjustment exceeds a balance limit. Nobody received this batch.'
            cursor.execute("UPDATE auction_adjustment_batch SET status='failed',error=?,appliedAt=? WHERE batchId=?",
                           error, now, batch_id)
            return 'failed', error
        updates.append((row_id, customer, npc, before, after))
    for row_id, customer, npc, before, after in updates:
        if customer is not None:
            cursor.execute('''UPDATE auction_participant SET balance=?
                WHERE eventId=? AND customerId=? AND balance=?''', after, event_id, customer, before)
        else:
            cursor.execute('''UPDATE auction_npc_participant SET balance=?
                WHERE eventId=? AND npcId=? AND balance=?''', after, event_id, npc, before)
        if cursor.rowcount != 1:
            raise AuctionError('adjustment_failed', 'A saved recipient balance changed. The batch is held.', 503)
        cursor.execute('UPDATE auction_adjustment_row SET beforeBalance=?,afterBalance=? WHERE rowId=?', before, after, row_id)
    cursor.execute("UPDATE auction_adjustment_batch SET status='applied',appliedAt=? WHERE batchId=?", now, batch_id)
    return 'applied', None


def admin_history(cursor, event_id):
    # Poll compact summaries; the durable SQL rows retain every before/after value.
    operations = cursor.execute('''SELECT TOP (30) o.requestId,o.action,o.status,o.error,b.mode,b.reason,
        (SELECT COUNT(*) FROM auction_adjustment_row r WHERE r.batchId=b.batchId),
        o.adminCustomerId,o.acceptedAt,o.appliedAt
        FROM auction_host_operation o LEFT JOIN auction_adjustment_batch b ON b.operationId=o.operationId
        WHERE o.eventId=? ORDER BY o.operationId DESC''', event_id)
    return [dict(request_id=request, action=action, status=status, error=error, mode=mode, reason=reason,
                 recipient_count=count, admin_id=f'customer:{admin}', accepted_at=accepted.isoformat()+'Z',
                 applied_at=applied.isoformat()+'Z' if applied else None)
            for request, action, status, error, mode, reason, count, admin, accepted, applied in operations]
