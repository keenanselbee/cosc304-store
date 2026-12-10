"""a shared sql auction with human bids and saved winnings"""
from contextlib import contextmanager
from datetime import timedelta, timezone
import json
import os
import re
from uuid import uuid4

from gruk.auction.contracts import AuctionError, DEFAULT_SETTINGS, integer, request_identity, validate_settings
from gruk.database.connection import get_connection, close_connection
from gruk.auction import sql_lifecycle as lifecycle
from gruk.auction import sql_balances
from gruk.auction import sql_npcs
from gruk.auction import sql_patron
from gruk.auction import sql_presentation
from gruk.auction import health
from gruk.auction import demo
from gruk.auction import class_crowd
from gruk.auction import class_bonus

BASIC_SETTINGS = dict(DEFAULT_SETTINGS, difficulty='off', crowd_scaling=False,
                      npc_round_funding=False, crowd_throws=False, patron_enabled=False)
EDITABLE_SETTINGS = {'opening', 'increment', 'bid_seconds', 'bid_extension_seconds', 'bid_max_seconds',
                     'gathering_seconds', 'intro_seconds', 'result_seconds', 'celebration_seconds', 'auto_start',
                     'grace_seconds', 'sleep_seconds', 'difficulty', 'crowd_scaling', 'npc_round_funding', 'crowd_throws',
                     'patron_enabled', 'patron_chance', 'patron_threshold', 'patron_min', 'patron_max', 'patron_cooldown', 'demo_mode'}


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


def milliseconds(value):
    return int(value.replace(tzinfo=timezone.utc).timestamp() * 1000) if value else None


def one(cursor, sql, *parameters):
    cursor.execute(sql, *parameters)
    row = cursor.fetchone()
    return dict(zip((column[0] for column in cursor.description), row)) if row else None


@contextmanager
def transaction(write=False, *, automation=False, require_health=False):
    connection = get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        # every writer takes the room lock first
        hint = 'XLOCK,HOLDLOCK' if write else 'HOLDLOCK'
        room = one(cursor, f'''SET XACT_ABORT ON; SET LOCK_TIMEOUT 5000;
            SELECT r.*,h.heartbeatAt,h.failedAt FROM auction_room r WITH ({hint})
            JOIN auction_event e ON e.eventId=r.eventId
            LEFT JOIN auction_scheduler_state h ON h.eventId=r.eventId WHERE e.isOpen=1;
            SELECT SYSUTCDATETIME();''')
        if not room:
            raise AuctionError('unavailable', 'The auction room has not been set up.', 503)
        room['rules'] = json.loads(room['settings']) if room['settings'] else BASIC_SETTINGS.copy()
        room['rules'].setdefault('demo_mode', False)
        # Separate statements in one batch: the clock runs only after the room
        # lock is acquired, without holding that lock across another driver trip.
        cursor.nextset()
        now = cursor.fetchone()[0]
        if (write or require_health) and not automation and os.getenv('APP_ENV') == 'production' and not health.available(room, now):
            raise AuctionError('unavailable', 'The auction is recovering. Please wait before trying again.', 503)
        yield cursor, room, now
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        close_connection(connection, cursor)


def person(cursor, room, actor, require_join=True):
    match = re.fullmatch(r'customer:([1-9][0-9]{0,9})', str(actor.get('id', '')))
    if not match or int(match[1]) > 2147483647:
        raise AuctionError('unauthenticated', 'Sign in again.', 401)
    user = one(cursor, '''SELECT c.customerId,c.userid,c.isAdmin,c.authVersion,p.balance,p.seat,p.isEligible,p.classDemoBonus
        FROM customer c LEFT JOIN auction_participant p ON p.customerId=c.customerId AND p.eventId=?
        WHERE c.customerId=? AND c.isActive=1''', room['eventId'], int(match[1]))
    if not user:
        raise AuctionError('unauthenticated', 'Sign in again.', 401)
    if 'auth_version' in actor and (type(actor['auth_version']) is not int or actor['auth_version'] != user['authVersion']):
        raise AuctionError('unauthenticated', 'Sign in again.', 401)
    if require_join and user['balance'] is None and not user['isAdmin']:
        raise AuctionError('not_joined', 'Speak to Gruk before entering the auction.', 403)
    return user


def current_round(cursor, room):
    return one(cursor, 'SELECT * FROM auction_round WHERE eventId=? AND isCurrent=1', room['eventId'])


def changed(cursor, room):
    cursor.execute('UPDATE auction_room SET revision=revision+1 WHERE eventId=?', room['eventId'])


def present(cursor, event_id, now):
    return {row[0] for row in cursor.execute('''SELECT DISTINCT p.customerId FROM auction_presence p
        JOIN customer c ON c.customerId=p.customerId
        JOIN auction_participant a ON a.eventId=p.eventId AND a.customerId=p.customerId
        WHERE p.eventId=? AND p.expiresAt>? AND c.isActive=1 AND a.isEligible=1''',
                                           event_id, now)}


def demo_availability(cursor, room, now):
    presentation = sql_presentation.room_state(room)
    occupied = cursor.execute('''SELECT TOP (1) 1 FROM auction_presence
        WHERE eventId=? AND expiresAt>?''', room['eventId'], now).fetchone()
    idle = room['phase'] == 'waiting' and not room['hasStarted'] and not current_round(cursor, room)
    status = ('queued' if presentation.get('class_demo_queued') else 'active' if room['rules']['demo_mode']
              else 'ready' if idle and not occupied else 'busy')
    return dict(status=status, can_queue=bool(idle and not occupied and status == 'ready'))


def demo_queue(action=None, actor=None):
    """Minimal public queue capability. No public roster, identity or host controls."""
    with transaction(bool(action), require_health=True) as (cursor, room, now):
        if action == 'cancel':
            if not actor or not person(cursor, room, actor, require_join=False)['isAdmin']:
                raise AuctionError('forbidden', 'Administrator access is required.', 403)
        elif action not in (None, 'queue'):
            raise AuctionError('invalid_input', 'Choose queue or cancel.', 422)
        available = demo_availability(cursor, room, now)
        if action == 'queue' and available['status'] != 'queued' and not available['can_queue']:
            raise AuctionError('round_busy', 'The auction must be empty and idle to queue a demo.')
        if action and ((action == 'queue' and available['can_queue']) or
                       (action == 'cancel' and available['status'] == 'queued')):
            presentation = sql_presentation.room_state(room)
            if action == 'queue':
                presentation['class_demo_queued'] = True
            else:
                presentation.pop('class_demo_queued', None)
            sql_presentation.save_room(cursor, room, presentation)
            changed(cursor, room)
            available = demo_availability(cursor, room, now)
        return available


def visit_state(actor):
    """Capture admission for one freshly opened auction document, not each poll."""
    with transaction() as (cursor, room, now):
        person(cursor, room, actor)
        ended = sql_presentation.room_state(room).get('completed_finale')
        return dict(event_id=room['eventId'], finale_id=ended['cue_id'] if ended else None)


def get_room_state(actor):
    with transaction() as (cursor, room, now):
        user = person(cursor, room, actor)
        # Read the same bounded snapshot under the room lock, with one driver
        # round trip for the lot, roster and recent bids. No state is cached across
        # requests or accounts; the shared lock still excludes every room writer.
        cursor.execute('''SET NOCOUNT ON;
            SELECT * FROM auction_round WHERE eventId=? AND isCurrent=1;
            SELECT npcId,name,seat,isEligible,balance
                FROM auction_npc_participant WHERE eventId=? ORDER BY npcId;
            SELECT c.customerId,c.userid,c.isAdmin,p.seat,p.isEligible,p.balance,c.characterRace,
                CASE WHEN c.isActive=1 AND p.isEligible=1 AND EXISTS (
                    SELECT 1 FROM auction_presence live WHERE live.eventId=p.eventId
                    AND live.customerId=p.customerId AND live.expiresAt>?) THEN 1 ELSE 0 END AS online
                FROM auction_participant p
                JOIN customer c ON c.customerId=p.customerId WHERE p.eventId=? AND p.seat IS NOT NULL
                ORDER BY p.seat;
            SELECT TOP (10) bidId,customerId,npcId,amount,acceptedAt FROM auction_bid
                WHERE roundId=(SELECT roundId FROM auction_round WHERE eventId=? AND isCurrent=1)
                ORDER BY bidId DESC;''', room['eventId'], room['eventId'], now, room['eventId'], room['eventId'])
        row = cursor.fetchone()
        lot = dict(zip((column[0] for column in cursor.description), row)) if row else None
        cursor.nextset()
        npc_rows = cursor.fetchall()
        cursor.nextset()
        customer_rows = cursor.fetchall()
        cursor.nextset()
        bid_rows = cursor.fetchall()
        presentation = sql_presentation.room_state(room)
        upcoming = None
        if not lot and room['phase'] in ('gathering', 'waking'):
            upcoming = catalogue_item(cursor, room,
                'astral-prism' if presentation.get('finale_queued') else
                presentation.get('next_item') or presentation.get('demo_preview', {}).get('slug'), preview=True)
        npc_diagnostics = sql_npcs.diagnostics(cursor, lot['roundId']) if lot and user['isAdmin'] else None
        if user['isAdmin']:
            admin_state = dict(pending_actions=sql_balances.admin_history(cursor, room['eventId']),
                                 finale_queued=bool(presentation.get('finale_queued')),
                                 next_item=catalogue_item(cursor, room, 'astral-prism' if presentation.get('finale_queued')
                                     else presentation['next_item'], preview=True)
                                     if presentation.get('finale_queued') or presentation.get('next_item') else None,
                                 can_queue_item=not lot or json.loads(lot['itemSnapshot'])['slug'] != 'astral-prism',
                                 balance_preview=sql_balances.preview(cursor, room['eventId']))
        patron = sql_patron.view(cursor, room['eventId'], lot['roundId'], user['customerId']) if lot and room['phase'] == 'results' else None
    # All SQL rows and account-specific extras are copied under the shared
    # room lock. Release it before formatting the response, so Python work
    # cannot delay the scheduler or bids. No snapshot is cached across users.
    roster = []
    joined = presentation.get('class_crowd', {}).get('joined', [])
    warming = list(class_crowd.BY_ID)[len(joined):len(joined) + 3] if room['rules']['demo_mode'] else []
    for npc, name, seat, eligible, balance in npc_rows:
        if npc >= 8 and npc not in joined and npc not in warming:
            continue
        row = dict(id=f'npc:{npc}', name=name, kind='npc', seat=seat, present=npc < 8 or npc in joined,
                   leading=bool(lot and lot['leaderNpcId'] == npc))
        if npc >= 8:
            row.update(kind='demo', visual_seat=class_crowd.BY_ID[npc]['visual_seat'])
        if user['isAdmin']:
            row.update(eligible=bool(eligible), balance=balance)
        roster.append(row)
    for customer_id, name, admin, seat, eligible, balance, race, online in customer_rows:
        row = dict(id=f'customer:{customer_id}', name=name, kind='admin' if admin else 'customer',
                   seat=seat, present=bool(online), race=race,
                   leading=bool(lot and lot['leaderId'] == customer_id))
        if user['isAdmin']:
            row.update(eligible=bool(eligible), balance=balance)
        roster.append(row)
    round_state, bids, result = None, [], None
    if lot:
        result = json.loads(lot['resultSnapshot']) if lot['resultSnapshot'] else None
        rules = json.loads(lot['settingsSnapshot'])
        leader_id = f'customer:{lot["leaderId"]}' if lot['leaderId'] else f'npc:{lot["leaderNpcId"]}' if lot['leaderNpcId'] else None
        leader = dict(id=leader_id, name=lot['leaderName']) if leader_id else None
        round_state = dict(id=lot['roundId'], item=json.loads(lot['itemSnapshot']), settings=rules,
                           opening=rules['opening'], increment=rules['increment'], amount=lot['offer'],
                           leader=leader, result=result, intro_started_at=milliseconds(lot['introStartedAt']),
                           bid_started_at=milliseconds(lot['bidStartedAt']), bid_deadline=milliseconds(lot['bidDeadline']),
                           hard_deadline=milliseconds(lot['hardDeadline']),
                           dialogue=sql_presentation.dialogue_state(lot)['dialogue'])
        if user['isAdmin']:
            round_state.update(npc_diagnostics)
        for bid_id, customer_id, npc_id, amount, accepted in bid_rows:
            bids.append(dict(id=bid_id, actor_id=f'customer:{customer_id}' if customer_id else f'npc:{npc_id}', round_id=lot['roundId'],
                             amount=amount, time=milliseconds(accepted)))
        bids.reverse()
    state = dict(simulation=False, available=os.getenv('APP_ENV') != 'production' or health.available(room, now),
                server_time=milliseconds(now), generation=room['generation'],
                revision=room['revision'], phase=room['phase'], deadline=milliseconds(room['deadline']),
                event_id=room['eventId'], completed_finale=presentation.get('completed_finale'),
                empty_deadline=milliseconds(room['emptyDeadline']), paused=bool(room['paused']), settings=room['rules'],
                settings_revision=room['settingsRevision'], next_settings=demo.effective_settings(room['rules']),
                can_change_demo=True,
                class_demo_queued=bool(presentation.get('class_demo_queued')),
                can_queue_class_demo=room['phase'] == 'waiting' and not room['hasStarted'] and not lot,
                demo_lineup=list(class_crowd.LINEUP) if room['rules']['demo_mode'] else None,
                demo_jump_pending=bool(presentation.get('demo_start_pending')),
                lineup_position=room['lineupPosition'],
                previous_item_slug=presentation.get('previous_item_slug') if lot or upcoming else
                    presentation.get('lineup_current', {}).get('slug'),
                next_item_slug='astral-prism' if presentation.get('finale_queued') else
                    presentation.get('next_item') or (demo.START_SLUG if presentation.get('demo_start_pending') else None),
                round=round_state, upcoming_item=upcoming, result=result, bids=bids,
                roster=roster, appearance_seed=f'sql-{room["eventId"]}',
                stage_clutter=presentation.get('older', []) + presentation['previous'] + presentation['current'], patron=None,
                juice=presentation['juice'], me=dict(id=actor['id'], name=user['userid'],
                balance=user['balance'] or 0, class_demo_bonus=user['classDemoBonus'] or 0,
                eligible=bool(user['isEligible']), is_admin=bool(user['isAdmin'])))
    if user['isAdmin']:
        state['admin'] = admin_state
    if lot and room['phase'] == 'results':
        state['patron'] = patron
    return state


def presence_person(cursor, room, actor, data):
    user = person(cursor, room, actor)
    if user['balance'] is None:
        raise AuctionError('not_joined', 'Speak to Gruk before entering the auction.', 403)
    if type(data.get('generation')) is not int or data['generation'] != room['generation']:
        raise AuctionError('stale_generation', 'The room restarted. Refresh its state.')
    require_current_visit(room, data)
    return user


def require_current_visit(room, data):
    ended = sql_presentation.room_state(room).get('completed_finale')
    if ended and data.get('finale_seen') != ended['cue_id']:
        raise AuctionError('finale_complete', 'This auction has ended. Return to the shop before entering again.')


def update_presence(actor, data, session_id):
    tab = request_identity(data.get('tab_id'))
    if type(data.get('visible')) is not bool or not re.fullmatch(r'[0-9a-f]{64}', session_id):
        raise AuctionError('invalid_input', 'Send a valid tab presence.', 422)
    if data['visible']:
        # Renewing an already-live tab changes neither roster membership nor
        # seats. Keep the shared room lock for generation/identity consistency,
        # and lock only this existing lease for its update. Financial writers
        # still exclude us with their room X lock; missing/expired tabs use the
        # ordinary exclusive arrival path below.
        with transaction(require_health=True) as (cursor, room, now):
            user = presence_person(cursor, room, actor, data)
            renewed = user['seat'] is not None and cursor.execute('''UPDATE auction_presence
                SET expiresAt=? OUTPUT INSERTED.tabId
                WHERE eventId=? AND customerId=? AND sessionHash=? AND tabId=? AND expiresAt>?''',
                now + timedelta(seconds=15), room['eventId'], user['customerId'], session_id, tab, now).fetchone()
        if renewed:
            return dict(state=get_room_state(actor))
    with transaction(True) as (cursor, room, now):
        user = presence_person(cursor, room, actor, data)
        event, customer = room['eventId'], user['customerId']
        if data['visible'] and user['seat'] is None:
            seat = -1 if user['isAdmin'] else cursor.execute('''SELECT COALESCE(MAX(seat)+1,7)
                FROM auction_participant WHERE eventId=? AND seat>=7''', event).fetchone()[0]
            if seat > 206:
                # Saved seats outlive browser visits. At the limit, reclaim one
                # offline seat under the same room lock instead of making 200
                # historical visitors permanently fill an otherwise empty room.
                retired = cursor.execute('''SELECT TOP (1) p.customerId,p.seat
                    FROM auction_participant p WHERE p.eventId=? AND p.seat>=7
                    AND NOT EXISTS (SELECT 1 FROM auction_presence v
                        WHERE v.eventId=p.eventId AND v.customerId=p.customerId AND v.expiresAt>?)
                    ORDER BY p.seat''', event, now).fetchone()
                if retired is None:
                    # A high saved seat does not mean every lower seat exists.
                    # Find the first gap without moving any present customer.
                    # The existing exclusive room lock serializes allocation.
                    seat = cursor.execute('''SELECT MIN(s.candidate) FROM (
                        SELECT 7 AS candidate UNION ALL
                        SELECT seat+1 FROM auction_participant
                        WHERE eventId=? AND seat BETWEEN 7 AND 205
                    ) s WHERE NOT EXISTS (SELECT 1 FROM auction_participant p
                        WHERE p.eventId=? AND p.seat=s.candidate)''', event, event).fetchone()[0]
                    if seat is None:
                        raise AuctionError('room_full', 'All customer seats are occupied.')
                else:
                    seat = retired[1]
                    cursor.execute('UPDATE auction_participant SET seat=NULL WHERE eventId=? AND customerId=?',
                                   event, retired[0])
            cursor.execute('UPDATE auction_participant SET seat=? WHERE eventId=? AND customerId=?', seat, event, customer)
        # The same room lock, identity checks and rollback apply. Send the small
        # heartbeat writes together so the room is not held across six round trips.
        accepted = cursor.execute('''SET NOCOUNT ON;
            DECLARE @event int=?,@customer int=?,@session char(64)=?,@tab varchar(80)=?,
                @now datetime2=?,@expires datetime2=?,@visible bit=?,@accepted bit=1;
            DELETE FROM auction_presence WHERE eventId=@event AND expiresAt<=@now;
            DELETE FROM auction_presence WHERE eventId=@event AND customerId=@customer
                AND sessionHash=@session AND tabId=@tab;
            IF @visible=1
            BEGIN
                IF (SELECT COUNT(*) FROM auction_presence WHERE eventId=@event AND customerId=@customer)>=4
                    SET @accepted=0;
                ELSE
                    INSERT INTO auction_presence(eventId,customerId,sessionHash,tabId,expiresAt)
                        VALUES (@event,@customer,@session,@tab,@expires);
            END
            IF @accepted=1 UPDATE auction_room SET revision=revision+1 WHERE eventId=@event;
            SELECT @accepted;''', event, customer, session_id, tab, now,
            now + timedelta(seconds=15), data['visible']).fetchone()[0]
        if not accepted:
            raise AuctionError('too_many_tabs', 'Use at most four active auction tabs.')
    return dict(state=get_room_state(actor))


def perform_action(actor, data):
    request_id = request_identity(data.get('request_id'))
    payload = encode(data)
    with transaction(True) as (cursor, room, now):
        user = person(cursor, room, actor)
        action = data.get('action')
        if action != 'bid' and not user['isAdmin']:
            raise AuctionError('forbidden', 'Administrator access is required.', 403)
        saved = one(cursor, '''SELECT payload,response FROM auction_request_receipt
            WHERE eventId=? AND customerId=? AND requestId=?''', room['eventId'], user['customerId'], request_id)
        if saved:
            if saved['payload'] != payload:
                raise AuctionError('request_conflict', 'This request ID was already used for another action.')
            receipt = json.loads(saved['response'])
        else:
            if type(data.get('generation')) is not int or data['generation'] != room['generation']:
                raise AuctionError('stale_generation', 'The room restarted. Refresh its state.')
            receipt = dict(request_id=request_id, status='applied')
            if action == 'bid':
                require_current_visit(room, data)
                receipt.update(status='accepted', bid_id=accept_bid(cursor, room, user, data, now))
            else:
                changes_display = action in ('pause', 'resume', 'settings', 'select_item',
                                             'queue_finale', 'cancel_finale', 'reset_room')
                if changes_display:
                    remember_displayed_item(cursor, room)
                admin_action(cursor, room, user, action, data, receipt, now)
                if changes_display:
                    lifecycle.refresh(cursor, room)
                    remember_displayed_item(cursor, room)
            cursor.execute('''INSERT INTO auction_request_receipt(eventId,customerId,requestId,payload,response)
                VALUES (?,?,?,?,?)''', room['eventId'], user['customerId'], request_id, payload, encode(receipt))
            changed(cursor, room)
        if receipt.get('operation_id'):
            receipt['status'], error = cursor.execute('''SELECT status,error FROM auction_host_operation
                WHERE eventId=? AND adminCustomerId=? AND requestId=?''',
                room['eventId'], user['customerId'], receipt['operation_id']).fetchone()
            if error:
                receipt['error'] = error
    return dict(receipt, state=get_room_state(actor))


def place_bid(actor, data):
    if data.get('action') != 'bid':
        raise AuctionError('invalid_input', 'Send a bid action.', 422)
    return perform_action(actor, data)


def accept_bid(cursor, room, user, data, now):
    lot = current_round(cursor, room)
    if not lot or type(data.get('round_id')) is not int or data['round_id'] != lot['roundId']:
        raise AuctionError('stale_round', 'That item is no longer accepting bids.')
    if room['phase'] != 'bidding' or now >= lot['bidDeadline']:
        raise AuctionError('round_closed', 'Bidding has closed for this item.')
    if not user['isEligible']:
        raise AuctionError('restricted', 'Bidding is unavailable for your account.', 403)
    if user['customerId'] not in present(cursor, room['eventId'], now):
        raise AuctionError('not_present', 'Reconnect to the auction before bidding.')
    if user['customerId'] == lot['leaderId']:
        raise AuctionError('already_leading', 'You are already leading.')
    amount = integer(data.get('amount'), 5, 1000000, 'Bid')
    rules = json.loads(lot['settingsSnapshot'])
    minimum = lot['offer'] + rules['increment'] if lot['offer'] else rules['opening']
    if amount < minimum:
        raise AuctionError('too_low', f'The next bid is at least {minimum} ears.', minimum=minimum)
    if amount > user['balance']:
        raise AuctionError('insufficient_funds', 'You do not have enough ears for that bid.')
    deadline = min(lot['hardDeadline'], max(lot['bidDeadline'], now + timedelta(seconds=rules['bid_extension_seconds'])))
    bid_id = cursor.execute('''INSERT INTO auction_bid(eventId,roundId,customerId,amount,requestId,acceptedAt)
        OUTPUT INSERTED.bidId VALUES (?,?,?,?,?,?)''', room['eventId'], lot['roundId'], user['customerId'],
                            amount, data['request_id'], now).fetchone()[0]
    cursor.execute('''UPDATE auction_round SET leaderId=?,leaderNpcId=NULL,leaderName=?,offer=?,bidDeadline=? WHERE roundId=?''',
                   user['customerId'], user['userid'], amount, deadline, lot['roundId'])
    cursor.execute('UPDATE auction_room SET deadline=? WHERE eventId=?', deadline, room['eventId'])
    sql_npcs.human_bid(cursor, lot, amount, bid_id, deadline, rules, now)
    return bid_id


def admin_action(cursor, room, user, action, data, receipt, now):
    event = room['eventId']
    if action in ('pause', 'resume'):
        cursor.execute('UPDATE auction_room SET paused=? WHERE eventId=?', action == 'pause', event)
        if room['phase'] not in lifecycle.BUSY_PHASES:
            lifecycle.discard_unstarted(cursor, room)
            online = present(cursor, event, now)
            phase = 'gathering' if action == 'resume' and online else 'waiting'
            deadline = now + timedelta(seconds=room['rules']['gathering_seconds']) if phase == 'gathering' else None
            cursor.execute('UPDATE auction_room SET phase=?,deadline=? WHERE eventId=?', phase, deadline, event)
    elif action == 'settings':
        changes = data.get('settings')
        if not isinstance(changes, dict) or set(changes) - EDITABLE_SETTINGS:
            raise AuctionError('invalid_settings', 'Choose basic bidding and timing settings.', 422)
        if type(data.get('settings_revision')) is not int or data['settings_revision'] != room['settingsRevision']:
            raise AuctionError('stale_settings', 'Settings changed. Reload before editing.')
        rules = validate_settings(room['rules'], changes)
        if rules['demo_mode'] != room['rules']['demo_mode']:
            if rules['demo_mode']:
                class_bonus.grant(cursor, event, now=now)
            lot = current_round(cursor, room)
            presentation = sql_presentation.room_state(room)
            presentation.pop('class_demo_queued', None)
            sql_presentation.save_room(cursor, room, presentation)
            preview = None if lot or room['phase'] not in ('gathering', 'waking') else catalogue_item(cursor, room,
                'astral-prism' if presentation.get('finale_queued') else
                presentation.get('next_item') or presentation.get('demo_preview', {}).get('slug'))
            if lot or preview:
                # Gathering already displays a lot. Keep that lot and its timing
                # even though its SQL round is created only after gathering ends.
                if preview:
                    presentation.setdefault('demo_preview', dict(slug=preview['slug'],
                        settings=demo.effective_settings(room['rules'])))
                presentation['demo_start_pending'] = bool(rules['demo_mode'] and
                    (preview['position'] if preview else room['lineupPosition']) < demo.start_position(cursor, event))
                sql_presentation.save_room(cursor, room, presentation)
            if not rules['demo_mode']:
                presentation.pop('demo_start_pending', None)
                sql_presentation.save_room(cursor, room, presentation)
        cursor.execute('UPDATE auction_room SET settings=?,settingsRevision=settingsRevision+1 WHERE eventId=?', encode(rules), event)
    elif action in ('queue_class_demo', 'cancel_class_demo'):
        if action == 'queue_class_demo' and not demo_availability(cursor, room, now)['can_queue']:
            raise AuctionError('round_busy', 'The auction must be empty and idle to queue a demo.')
        state = sql_presentation.room_state(room)
        if action == 'queue_class_demo':
            state['class_demo_queued'] = True
        else:
            state.pop('class_demo_queued', None)
        sql_presentation.save_room(cursor, room, state)
        receipt['status'] = 'queued' if action == 'queue_class_demo' else 'cancelled'
    elif action in ('queue_finale', 'cancel_finale'):
        lot = current_round(cursor, room)
        if lot and json.loads(lot['itemSnapshot'])['slug'] == 'astral-prism':
            raise AuctionError('round_busy', 'The Astral Prism round has already started.')
        if action == 'queue_finale' and not catalogue_item(cursor, room, 'astral-prism'):
            raise AuctionError('invalid_item', 'Import the Astral Prism catalogue before queuing it.', 422)
        presentation = sql_presentation.room_state(room)
        presentation['finale_queued'] = action == 'queue_finale'
        # The finale temporarily overrides an ordinary choice. Cancel restores it.
        sql_presentation.save_room(cursor, room, presentation)
        receipt['status'] = 'queued' if action == 'queue_finale' else 'cancelled'
    elif action == 'patron_test':
        # Only this authenticated host is queued; client recipient/amount fields
        # never select a beneficiary or value. The existing receipt protects retries.
        sql_patron.queue_test(cursor, room, user)
        receipt['status'] = 'queued'
    elif action == 'restrict':
        target = data.get('actor_id')
        match = re.fullmatch(r'(customer|npc):([1-9][0-9]{0,9})', target) if isinstance(target, str) else None
        if not match or int(match[2]) > 2147483647 or type(data.get('restricted')) is not bool:
            raise AuctionError('invalid_input', 'Choose a participant and restriction state.', 422)
        if match[1] == 'npc':
            if int(match[2]) > 7:
                raise AuctionError('invalid_input', 'Choose an NPC in this auction.', 422)
            cursor.execute('UPDATE auction_npc_participant SET isEligible=? WHERE eventId=? AND npcId=?',
                           not data['restricted'], event, int(match[2]))
        else:
            cursor.execute('''UPDATE p SET isEligible=? FROM auction_participant p
                JOIN customer c ON c.customerId=p.customerId
                WHERE p.eventId=? AND p.customerId=? AND c.isAdmin=0''', not data['restricted'], event, int(match[2]))
        if cursor.rowcount != 1:
            raise AuctionError('invalid_input', 'Choose a participant in this auction.', 422)
    elif action == 'reset_room':
        cursor.execute('''INSERT INTO auction_host_operation
            (eventId,adminCustomerId,requestId,action,status,acceptedAt)
            VALUES (?,?,?,'reset_room','queued',?)''', event, user['customerId'], data['request_id'], now)
        receipt.update(status='queued', operation_id=data['request_id'])
        lifecycle.apply_pending(cursor, room, now, present(cursor, event, now))
    elif action == 'adjust_balances':
        sql_balances.queue_adjustment(cursor, room, user, data, now)
        receipt.update(status='queued', operation_id=data['request_id'])
        lifecycle.apply_pending(cursor, room, now, present(cursor, event, now))
    elif action == 'grant_item':
        if user['balance'] is None:
            raise AuctionError('not_joined', 'Enter the auction once before receiving a gift.', 403)
        slug = data.get('slug')
        if not isinstance(slug, str) or not re.fullmatch(r'[a-z0-9-]{1,64}', slug):
            raise AuctionError('invalid_item', 'Choose an enabled collectible.', 422)
        item = catalogue_item(cursor, room, slug)
        if not item:
            raise AuctionError('invalid_item', 'Choose an enabled collectible.', 422)
        if item['slug'] == 'unobtainium':
            raise AuctionError('not_collectible', 'Unobtainium vanishes and cannot be granted.', 422)
        award = dict(round_id=None, item=item, outcome='sold', source='admin_grant',
                     admin_id=f'customer:{user["customerId"]}', request_id=data['request_id'],
                     winner_id=f'customer:{user["customerId"]}', winner_name=user['userid'],
                     offer=0, charge=0, simulation=False, settled_at=milliseconds(now),
                     post_sale_at=None, cue_id=None, crowd_throws=[])
        if item.get('deed'):
            award['deed_id'] = 'GRUK-' + uuid4().hex.upper()
        award['award_id'] = cursor.execute('''INSERT INTO auction_award
            (eventId,itemId,customerId,ownerName,source,grantCustomerId,charge,awardedAt,deedId,resultSnapshot)
            OUTPUT INSERTED.awardId VALUES (?,?,?,?,'admin_grant',?,0,?,?,?)''',
            event, item['id'], user['customerId'], user['userid'], user['customerId'],
            now, award.get('deed_id'), encode(award)).fetchone()[0]
        from gruk.auction.deed_queue import preview
        preview(cursor, award)
        receipt['award'] = award
    elif action == 'select_item':
        lot = current_round(cursor, room)
        if lot and json.loads(lot['itemSnapshot'])['slug'] == 'astral-prism':
            raise AuctionError('round_busy', 'The Astral Prism round has already started.')
        if not isinstance(data.get('slug'), str) or len(data['slug']) > 64:
            raise AuctionError('invalid_item', 'Choose an enabled auction item.', 422)
        item = one(cursor, '''SELECT q.position FROM auction_event_item q JOIN auction_item i ON i.itemId=q.itemId
            WHERE q.eventId=? AND (q.isEnabled=1 OR i.slug='big-friendly-greeting-device') AND i.slug=?
            ''', event, data['slug'])
        if not item:
            raise AuctionError('invalid_item', 'Choose an enabled auction item.', 422)
        # The latest explicit selection wins, including a previously queued finale.
        # Resolve its shared catalogue position when the next round is created.
        presentation = sql_presentation.room_state(room)
        presentation['next_item'] = data['slug']
        presentation['finale_queued'] = False
        presentation.pop('demo_start_pending', None)
        if presentation.get('demo_preview'):
            presentation['demo_preview']['slug'] = data['slug']
        sql_presentation.save_room(cursor, room, presentation)
        receipt['status'] = 'queued'
    else:
        raise AuctionError('unsupported_action', 'That control is not part of the basic SQL auction.', 422)


def remember_displayed_item(cursor, room):
    """Save display changes under the writer lock, never during state polling."""
    lot = current_round(cursor, room)
    state = sql_presentation.room_state(room)
    item = json.loads(lot['itemSnapshot']) if lot else None
    if not lot and room['phase'] in ('gathering', 'waking'):
        item = catalogue_item(cursor, room,
            'astral-prism' if state.get('finale_queued') else
            state.get('next_item') or state.get('demo_preview', {}).get('slug'), preview=True)
    if item:
        sql_presentation.remember_item(state, item['slug'], lot['roundId'] if lot else None)
        if encode(state) != room.get('presentationState'):
            sql_presentation.save_room(cursor, room, state)


def catalogue_item(cursor, room, slug=None, *, preview=False):
    position = 'q.position'
    demo_filter = ''
    if not slug and room['rules'].get('demo_mode'):
        demo_filter = ' AND i.slug IN (' + ','.join('?' for _ in class_crowd.LINEUP) + ')'
    item = one(cursor, f'''SELECT TOP (1) i.itemId AS id,i.slug,i.itemName AS name,i.kind,i.description,
        i.imagePath AS image,i.effectKey AS effect,i.displayHeight AS height,i.introduction,
        i.salesPitch AS sales_pitch,i.presentation,i.speakerName AS speaker,{position} AS position,
        i.deedContent,i.npcInterest AS npc_interest,i.unsoldComment AS unsold_comment
        FROM auction_event_item q JOIN auction_item i ON i.itemId=q.itemId
        WHERE q.eventId=? AND ((q.isEnabled=1 AND i.slug<>'big-friendly-greeting-device')
            OR (i.slug IN ('astral-prism','big-friendly-greeting-device') AND i.slug=?))
        AND (? IS NULL OR i.slug=?) AND (? IS NOT NULL OR ({position})>=?)
        {demo_filter} ORDER BY position''', room['eventId'], slug, slug, slug, slug, room['lineupPosition'],
        *(class_crowd.LINEUP if demo_filter else ()))
    if not item:
        return
    if preview:
        # Public display metadata only; no round, speech, bid or settlement exists yet.
        return {key: item[key] for key in ('slug', 'name', 'kind')}
    deed = item.pop('deedContent')
    if deed:
        item['deed'] = json.loads(deed)
    item['lines'] = [dict(cue=row[0], text=row[1]) for row in cursor.execute(
        'SELECT cue,lineText FROM auction_item_line WHERE itemId=? ORDER BY lineNumber', item['id'])]
    return item


def new_round(cursor, room, now):
    presentation = sql_presentation.room_state(room)
    queued = presentation.get('finale_queued', False)
    next_item = presentation.pop('next_item', None)
    preview = presentation.pop('demo_preview', None)
    item = catalogue_item(cursor, room, 'astral-prism' if queued else next_item or (preview['slug'] if preview else None))
    if not item:
        cursor.execute("""UPDATE auction_room SET phase='waiting',deadline=NULL,
            paused=1,lineupPosition=1,hasStarted=0 WHERE eventId=?""", room['eventId'])
        return
    if queued or next_item or preview:
        presentation['finale_queued'] = False
        if next_item and not preview:
            presentation.pop('demo_start_pending', None)
        sql_presentation.save_room(cursor, room, presentation)
    round_rules = preview['settings'] if preview and not queued else demo.effective_settings(room['rules'])
    round_id = cursor.execute('''INSERT INTO auction_round(eventId,generation,itemId,itemSnapshot,settingsSnapshot,introStartedAt)
        OUTPUT INSERTED.roundId VALUES (?,?,?,?,?,?)''', room['eventId'], room['generation'], item['id'], encode(item), encode(round_rules), now).fetchone()[0]
    sql_npcs.create_round(cursor, dict(room, rules=round_rules), round_id, item, present(cursor, room['eventId'], now), now)
    sql_presentation.new_round(cursor, room, round_id, item)
    cursor.execute('''UPDATE auction_room SET phase='introduction',deadline=?,lineupPosition=?,hasStarted=1 WHERE eventId=?''',
                   now + timedelta(seconds=round_rules['intro_seconds']),
                   item['position'], room['eventId'])


def save_result(cursor, room, lot, now):
    if lot['outcome']:
        return json.loads(lot['resultSnapshot'])
    if room['phase'] != 'bidding' or not lot['isCurrent'] or now < lot['bidDeadline']:
        raise AuctionError('round_open', 'The bidding window has not closed.')
    item, rules = json.loads(lot['itemSnapshot']), json.loads(lot['settingsSnapshot'])
    outcome = 'unsold' if not lot['offer'] else 'vanished' if item['slug'] == 'unobtainium' else 'sold'
    charge = lot['offer'] if outcome == 'sold' else 0
    if charge:
        if lot['leaderNpcId']:
            cursor.execute('''UPDATE auction_npc_participant SET balance=balance-?
                WHERE eventId=? AND npcId=? AND balance>=?''', charge, room['eventId'], lot['leaderNpcId'], charge)
        else:
            cursor.execute('''UPDATE auction_participant SET balance=balance-?
                WHERE eventId=? AND customerId=? AND balance>=?''', charge, room['eventId'], lot['leaderId'], charge)
        if cursor.rowcount != 1:
            raise AuctionError('settlement_failed', 'The winning balance needs review. The round is held.', 503)
    result = dict(round_id=lot['roundId'], item=item, outcome=outcome, offer=lot['offer'], charge=charge, simulation=False,
                  winner_id=f'customer:{lot["leaderId"]}' if lot['leaderId'] else f'npc:{lot["leaderNpcId"]}' if lot['leaderNpcId'] else None,
                  winner_name=lot['leaderName'], settled_at=milliseconds(now), post_sale_at=milliseconds(now) + 3000,
                  cue_id=f'sql:{room["eventId"]}:{lot["roundId"]}', crowd_throws=[])
    duration = sql_presentation.result(cursor, room, lot, result,
        present(cursor, room['eventId'], now) if rules['crowd_throws'] or item['slug'] == 'astral-prism' else set())
    if outcome == 'sold':
        if item.get('deed') and lot['leaderId']:
            result['deed_id'] = 'GRUK-' + uuid4().hex.upper()
        result['source'] = 'auction'
        result['award_id'] = cursor.execute('''INSERT INTO auction_award
            (eventId,roundId,itemId,customerId,npcId,ownerName,source,charge,awardedAt,deedId,resultSnapshot)
            OUTPUT INSERTED.awardId VALUES (?,?,?,?,?,?,'auction',?,?,?,?)''',
            room['eventId'], lot['roundId'], lot['itemId'], lot['leaderId'], lot['leaderNpcId'], lot['leaderName'],
            charge, now, result.get('deed_id'), encode(result)).fetchone()[0]
        from gruk.auction.deed_queue import preview
        preview(cursor, result)
    cursor.execute('''UPDATE auction_round SET outcome=?,charge=?,settledAt=?,resultSnapshot=? WHERE roundId=?''',
                   outcome, charge, now, encode(result), lot['roundId'])
    cursor.execute("UPDATE auction_room SET phase='celebration',deadline=? WHERE eventId=?",
                   now + timedelta(seconds=duration), room['eventId'])
    changed(cursor, room)
    return result


def settle_round(round_id, operation_id):
    request_identity(operation_id)
    integer(round_id, 1, 2147483647, 'Round')
    with transaction(True) as (cursor, room, now):
        lot = one(cursor, 'SELECT * FROM auction_round WHERE eventId=? AND roundId=?', room['eventId'], round_id)
        if not lot:
            raise AuctionError('stale_round', 'That round does not exist.')
        return save_result(cursor, room, lot, now)


def advance(cursor, room, now):
    # NULL is only meaningful while waiting. Never advertise a healthy loop
    # while a timed phase cannot advance; do not guess at a financial repair.
    if room['phase'] not in ('waiting', 'gathering', 'waking', 'introduction',
                             'bidding', 'celebration', 'results', 'sleeping') or (
            room['phase'] != 'waiting' and room['deadline'] is None):
        raise AuctionError('unavailable', 'The auction phase needs review.', 503)
    online = present(cursor, room['eventId'], now)
    presentation = sql_presentation.room_state(room)
    if presentation.get('class_demo_queued'):
        customers = {r[0] for r in cursor.execute('''SELECT DISTINCT a.customerId FROM auction_presence a
            JOIN customer c ON c.customerId=a.customerId WHERE a.eventId=? AND a.expiresAt>?
            AND c.isAdmin=0 AND c.isActive=1''', room['eventId'], now)}
        if not online.intersection(customers):
            return  # The host can queue, sign out and record a fresh customer's arrival.
        presentation.pop('class_demo_queued')
        presentation.pop('class_crowd', None)
        presentation.pop('next_item', None)
        presentation.pop('demo_preview', None)
        presentation['finale_queued'] = False
        sql_presentation.save_room(cursor, room, presentation)
        room['rules'] = dict(room['rules'], demo_mode=True)
        cursor.execute('''UPDATE auction_room SET settings=?,settingsRevision=settingsRevision+1,
            lineupPosition=1,paused=0 WHERE eventId=?''', encode(room['rules']), room['eventId'])
        lifecycle.refresh(cursor, room)
    previous_display = (room['phase'], room['generation'])
    # An existing room may predate display tracking. Capture its current item
    # before advancing, without inventing history from catalogue neighbours.
    if room['phase'] not in ('waiting', 'sleeping') and not sql_presentation.room_state(room).get('lineup_current'):
        remember_displayed_item(cursor, room)
    lifecycle.apply_pending(cursor, room, now, online)
    if lifecycle.observe_presence(cursor, room, now, online):
        return
    phase = room['phase']
    if room['rules']['demo_mode'] and class_crowd.tick(cursor, room, current_round(cursor, room), online, now):
        changed(cursor, room)
    if phase in ('gathering', 'waking') and previous_display != (phase, room['generation']):
        remember_displayed_item(cursor, room)
    lot = None
    if phase == 'results':
        lot = current_round(cursor, room)
        if not lot:
            raise AuctionError('unavailable', 'The current result needs review.', 503)
        if sql_patron.deliver(cursor, room, lot, now):
            changed(cursor, room)
    if phase == 'waiting':
        if not online or room['paused'] or not (room['rules']['auto_start'] or room['rules']['demo_mode']):
            return
        if room['hasStarted']:
            new_round(cursor, room, now)
        else:
            cursor.execute("UPDATE auction_room SET phase='gathering',deadline=? WHERE eventId=?",
                           now + timedelta(seconds=room['rules']['gathering_seconds']), room['eventId'])
            lifecycle.refresh(cursor, room)
            remember_displayed_item(cursor, room)
    elif now < room['deadline']:
        if phase == 'bidding':
            lot = current_round(cursor, room)
            if lot and sql_npcs.tick(cursor, lot, online, now, demo=room['rules']['demo_mode']):
                changed(cursor, room)
            if lot and sql_presentation.speak(cursor, room, lot, now, online):
                changed(cursor, room)
        return
    elif phase in ('gathering', 'waking'):
        if not online or room['paused']:
            return
        else:
            new_round(cursor, room, now)
    else:
        lot = lot or current_round(cursor, room)
        if not lot:
            raise AuctionError('unavailable', 'The current round needs review.', 503)
        rules = json.loads(lot['settingsSnapshot'])
        if phase == 'introduction':
            if not online or room['paused']:
                return
            deadline = now + timedelta(seconds=rules['bid_seconds'])
            cursor.execute('UPDATE auction_round SET bidStartedAt=?,bidDeadline=?,hardDeadline=? WHERE roundId=?',
                           now, deadline, now + timedelta(seconds=rules['bid_max_seconds']), lot['roundId'])
            cursor.execute("UPDATE auction_room SET phase='bidding',deadline=? WHERE eventId=?", deadline, room['eventId'])
            sql_npcs.start_bidding(cursor, lot['roundId'], now)
            sql_presentation.start_bidding(cursor, lot, now)
        elif phase == 'bidding':
            save_result(cursor, room, lot, now)
            return
        elif phase == 'celebration':
            if json.loads(lot['resultSnapshot']).get('finale_ends_at'):
                finish_finale(cursor, room, lot, now)
                changed(cursor, room)
                return
            deadline = now + timedelta(seconds=rules['result_seconds'])
            if json.loads(lot['itemSnapshot'])['slug'] != 'astral-prism':
                sql_patron.plan(cursor, room, lot, now, deadline)
            cursor.execute("UPDATE auction_room SET phase='results',deadline=? WHERE eventId=?",
                           deadline, room['eventId'])
        elif phase == 'results':
            cursor.execute('UPDATE auction_round SET isCurrent=0 WHERE roundId=?', lot['roundId'])
            if json.loads(lot['itemSnapshot'])['slug'] == 'astral-prism':
                finish_finale(cursor, room, lot, now)
                online = set()
            else:
                presentation = sql_presentation.room_state(room)
                jump = presentation.pop('demo_start_pending', False)
                restart = json.loads(lot['itemSnapshot'])['slug'] == 'big-friendly-greeting-device'
                if restart:
                    presentation.pop('demo_preview', None)
                    if room['rules'].get('demo_mode'):
                        room['rules'] = dict(room['rules'], demo_mode=False)
                        cursor.execute('UPDATE auction_room SET settings=?,settingsRevision=settingsRevision+1 WHERE eventId=?',
                                       encode(room['rules']), room['eventId'])
                if jump or restart:
                    sql_presentation.save_room(cursor, room, presentation)
                position = 1 if restart else room['lineupPosition'] + 1
                if jump and not restart and not presentation.get('next_item') and not presentation.get('finale_queued'):
                    position = max(position, demo.start_position(cursor, room['eventId']))
                cursor.execute('''UPDATE auction_room SET phase='waiting',deadline=NULL,
                    lineupPosition=? WHERE eventId=?''', position, room['eventId'])
            lifecycle.refresh(cursor, room)
            lifecycle.apply_pending(cursor, room, now, online)
    changed(cursor, room)


def finish_finale(cursor, room, lot, now):
    """End one run atomically; stale documents cannot create fresh presence."""
    result = json.loads(lot['resultSnapshot'])
    if room['rules'].get('demo_mode'):
        room['rules'] = dict(room['rules'], demo_mode=False)
        cursor.execute('UPDATE auction_room SET settings=?,settingsRevision=settingsRevision+1 WHERE eventId=?',
                       encode(room['rules']), room['eventId'])
    sql_presentation.reset(cursor, room)
    presentation = sql_presentation.room_state(room)
    presentation['completed_finale'] = dict(cue_id=result['cue_id'], round_id=lot['roundId'], spell=result.get('spell'),
                                           ended_at=milliseconds(now))
    sql_presentation.save_room(cursor, room, presentation)
    cursor.execute('UPDATE auction_round SET isCurrent=0 WHERE roundId=?', lot['roundId'])
    cursor.execute('DELETE FROM auction_presence WHERE eventId=?', room['eventId'])
    # Preserve an explicit host pause and auto-start setting. Normal runs are
    # unpaused but empty: only new admission can start gathering again.
    cursor.execute('''UPDATE auction_room SET phase='waiting',deadline=NULL,
        lineupPosition=1,hasStarted=0,generation=generation+1,
        emptyDeadline=NULL,idleSleepSeconds=NULL WHERE eventId=?''', room['eventId'])
    lifecycle.refresh(cursor, room)
    lifecycle.apply_pending(cursor, room, now, set())


def tick():
    with transaction(True, automation=True) as (cursor, room, now):
        advance(cursor, room, now)
        cursor.execute('''IF NOT EXISTS (SELECT 1 FROM auction_scheduler_state WHERE eventId=?)
            INSERT INTO auction_scheduler_state(eventId) VALUES (?)''', room['eventId'], room['eventId'])
        # Health commits with advancement; a failed settlement cannot publish a healthy tick.
        cursor.execute('''UPDATE auction_scheduler_state SET heartbeatAt=SYSUTCDATETIME(),failedAt=NULL,errorCode=NULL
            WHERE eventId=?''', room['eventId'])


def get_winnings(actor):
    with transaction() as (cursor, room, now):
        user = person(cursor, room, actor, require_join=False)
        rows = cursor.execute('''SELECT TOP (100) resultSnapshot,awardId FROM (
            SELECT resultSnapshot,awardId,awardedAt,awardId AS sequence
                FROM auction_award WHERE customerId=?
            UNION ALL
            SELECT resultSnapshot,NULL,settledAt,roundId
                FROM auction_round WHERE leaderId=? AND outcome='vanished') AS winnings
            ORDER BY awardedAt DESC,sequence DESC''', user['customerId'], user['customerId'])
        results = []
        for snapshot, award_id in rows:
            result = json.loads(snapshot)
            if award_id is not None:
                result['award_id'] = award_id
            results.append(result)
        return results


def get_loot_notice(actor):
    """Read the current event's latest owned sale without loading winnings history."""
    with transaction() as (cursor, room, now):
        user = person(cursor, room, actor, require_join=False)
        latest = cursor.execute('''SELECT COALESCE(MAX(awardId),0) FROM auction_award
            WHERE eventId=? AND customerId=?''',
                                room['eventId'], user['customerId']).fetchone()[0]
        return dict(actor_id=actor['id'], scope=f'sql:{room["eventId"]}', latest=latest)


def _owned_award(actor, identity_column, identity, require_deed=False):
    integer(identity, 1, 2147483647, 'Award' if identity_column == 'awardId' else 'Round')
    match = re.fullmatch(r'customer:([1-9][0-9]{0,9})', str(actor.get('id', '')))
    if not match or int(match[1]) > 2147483647:
        raise AuctionError('unauthenticated', 'Sign in again.', 401)
    connection = get_connection(autocommit=True)
    cursor = None
    try:
        cursor = connection.cursor()
        # Saved ownership is immutable and independent of the current room.
        # One read checks the active account and award without taking a room
        # lock or making bids wait for a gallery's image authorization.
        # The column is selected only by the two explicit internal wrappers below.
        row = cursor.execute(f'''SELECT a.resultSnapshot,a.awardId FROM customer c
            LEFT JOIN auction_award a ON a.customerId=c.customerId
                AND a.{identity_column}=? AND (?=0 OR a.deedId IS NOT NULL)
            WHERE c.customerId=? AND c.isActive=1''', identity, require_deed, int(match[1])).fetchone()
        if not row:
            raise AuctionError('unauthenticated', 'Sign in again.', 401)
        if row[0] is None:
            raise AuctionError('not_owned', 'You do not own that collectible.', 404)
        return dict(json.loads(row[0]), award_id=row[1])
    finally:
        close_connection(connection, cursor)


def owned_image(actor, round_id):
    return _owned_award(actor, 'roundId', round_id)['item']


def owned_deed(actor, round_id):
    return _owned_award(actor, 'roundId', round_id, require_deed=True)


def owned_award(actor, award_id, *, require_deed=False):
    return _owned_award(actor, 'awardId', award_id, require_deed=require_deed)


def adjust_auction_balances(actor, data):
    if data.get('action') != 'adjust_balances':
        raise AuctionError('invalid_input', 'Send a balance adjustment action.', 422)
    return perform_action(actor, data)
