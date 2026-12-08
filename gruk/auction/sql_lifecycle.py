"""Durable room transitions, called with the auction room write lock held."""
from datetime import timedelta
from gruk.auction import sql_balances, sql_presentation


BUSY_PHASES = ('bidding', 'celebration', 'results')


def refresh(cursor, room):
    row = cursor.execute('''SELECT phase,deadline,paused,hasStarted,emptyDeadline,
        idleSleepSeconds,generation,lineupPosition FROM auction_room WHERE eventId=?''', room['eventId']).fetchone()
    room.update(zip((column[0] for column in cursor.description), row))


def discard_unstarted(cursor, room):
    # Preserve history and never retire an accepted bid or an unsettled open lot.
    discarded = {row[0] for row in cursor.execute('''UPDATE auction_round SET isCurrent=0
        OUTPUT DELETED.roundId
        WHERE eventId=? AND isCurrent=1 AND bidStartedAt IS NULL''', room['eventId']).fetchall()}
    state = sql_presentation.room_state(room)
    current = state.get('lineup_current', {})
    if discarded and current.get('round_id') in discarded:
        # This introduction never reached bidding. Its wake/resume is still the
        # same displayed item, not a second completed turn through the lineup.
        current['round_id'] = None
        if current.get('slug') == 'big-friendly-greeting-device':
            # A manual-only lot cannot be rediscovered by automatic ordering.
            state.setdefault('next_item', current['slug'])
        sql_presentation.save_room(cursor, room, state)


def reset(cursor, room, now, online):
    discard_unstarted(cursor, room)
    sql_presentation.reset(cursor, room)
    phase = 'gathering' if online and not room['paused'] else 'waiting'
    deadline = now + timedelta(seconds=room['rules']['gathering_seconds']) if phase == 'gathering' else None
    cursor.execute('''UPDATE auction_room SET generation=generation+1,lineupPosition=1,
        hasStarted=0,emptyDeadline=NULL,idleSleepSeconds=NULL,phase=?,deadline=?,revision=revision+1
        WHERE eventId=?''', phase, deadline, room['eventId'])
    cursor.execute('DELETE FROM auction_presence WHERE eventId=? AND expiresAt<=?', room['eventId'], now)
    refresh(cursor, room)


def apply_pending(cursor, room, now, online):
    if room['phase'] in BUSY_PHASES:
        return
    operations = list(cursor.execute('''SELECT operationId,action FROM auction_host_operation
        WHERE eventId=? AND status='queued' ORDER BY operationId''', room['eventId']))
    for operation_id, action in operations:
        if action == 'reset_room':
            reset(cursor, room, now, online)
            status, error = 'applied', None
        else:
            status, error = sql_balances.apply_batch(cursor, room['eventId'], operation_id, now)
        cursor.execute('UPDATE auction_host_operation SET status=?,error=?,appliedAt=? WHERE operationId=?',
                       status, error, now, operation_id)
        cursor.execute('UPDATE auction_room SET revision=revision+1 WHERE eventId=?', room['eventId'])


def observe_presence(cursor, room, now, online):
    """Persist an empty episode and prefer a valid returning lease over expiry."""
    event = room['eventId']
    if online:
        if room['emptyDeadline'] is not None or room['idleSleepSeconds'] is not None:
            cursor.execute('''UPDATE auction_room SET emptyDeadline=NULL,idleSleepSeconds=NULL,
                revision=revision+1 WHERE eventId=?''', event)
        if room['phase'] == 'sleeping' and not room['paused']:
            cursor.execute('''UPDATE auction_room SET phase='waking',deadline=?,revision=revision+1
                WHERE eventId=?''', now + timedelta(seconds=3), event)
    elif room['phase'] != 'sleeping' and room['emptyDeadline'] is None and (
            room['hasStarted'] or room['phase'] != 'waiting'):
        cursor.execute('''UPDATE auction_room SET emptyDeadline=?,idleSleepSeconds=?,revision=revision+1
            WHERE eventId=?''', now + timedelta(seconds=room['rules']['grace_seconds']),
                       room['rules']['sleep_seconds'], event)
    refresh(cursor, room)
    if not online and room['phase'] == 'sleeping':
        if now >= room['deadline']:
            reset(cursor, room, now, online)
        return True
    if not online and room['emptyDeadline'] and now >= room['emptyDeadline'] and room['phase'] not in BUSY_PHASES:
        discard_unstarted(cursor, room)
        cursor.execute('''UPDATE auction_room SET phase='sleeping',deadline=?,emptyDeadline=NULL,
            revision=revision+1 WHERE eventId=?''', now + timedelta(seconds=room['idleSleepSeconds']), event)
        refresh(cursor, room)
        return True
    return False
