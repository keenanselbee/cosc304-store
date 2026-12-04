"""SQL fixture for check-auction-watchdog.cjs; generated local rehearsals only."""
import json
import os
import re
import sys
import time
from uuid import uuid4

sys.path.insert(0, '/app')
from gruk.auction import sql_backend as backend, health
from gruk.auction.contracts import AuctionError
from gruk.database.connection import get_connection, close_connection


def sql(query, *args):
    connection = get_connection()
    cursor = None
    try:
        cursor = connection.cursor().execute(query, *args)
        rows = [tuple(row) for row in cursor.fetchall()] if cursor.description else []
        connection.commit()
        return rows
    finally:
        close_connection(connection, cursor)


def main():
    if not re.fullmatch(r'gruk-auction-check-[a-f0-9]{12}', os.getenv('GRUK_REHEARSAL_ID', '')):
        raise RuntimeError('Only a generated local rehearsal can use this fixture')
    action = sys.argv[1]
    event = sql('SELECT eventId FROM auction_event WHERE isOpen=1')[0][0]
    if action == 'ready':
        until = time.monotonic() + 90
        while True:
            phase, paused = sql('SELECT phase,paused FROM auction_room WHERE eventId=?', event)[0]
            assert paused, 'Finish the browser rehearsal before injecting faults'
            if phase == 'waiting':
                print(json.dumps(dict(ready=True)))
                return
            assert time.monotonic() < until, 'Paused fixture did not finish its result/sleep'
            time.sleep(1)
    if action == 'prepare':
        phase, paused, saved = sql('SELECT phase,paused,settings FROM auction_room WHERE eventId=?', event)[0]
        assert phase == 'waiting' and paused, 'Finish the browser rehearsal before injecting faults'
        settings = dict(json.loads(saved), difficulty='off', patron_enabled=False,
                        bid_seconds=30, bid_max_seconds=30)
        position = sql('''SELECT q.position FROM auction_event_item q JOIN auction_item i ON i.itemId=q.itemId
            WHERE q.eventId=? AND i.slug='thundergrumble' ''', event)[0][0]
        sql('UPDATE auction_room SET settings=?,lineupPosition=? WHERE eventId=?', json.dumps(settings), position, event)
        customer = sql("INSERT INTO customer(userid,isActive,isAdmin) OUTPUT INSERTED.customerId VALUES ('Watchdog Customer',1,0)")[0][0]
        sql("INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance) VALUES (?,?,'hundreds',100,100)", event, customer)
        actor = dict(id=f'customer:{customer}', name='Watchdog Customer', is_admin=False)
        # The caller stops the scheduler first. All writes target fresh local SQL.
        sql('DELETE FROM auction_presence WHERE eventId=?', event)
        sql("UPDATE auction_room SET paused=0 WHERE eventId=?", event)
        backend.update_presence(actor, dict(tab_id='watchdog-test-tab', visible=True,
            generation=backend.get_room_state(actor)['generation']), 'b' * 64)
        backend.tick()
        for _ in range(2):
            if backend.get_room_state(actor)['phase'] == 'bidding':
                break
            sql('UPDATE auction_room SET deadline=DATEADD(second,-1,SYSUTCDATETIME()) WHERE eventId=?', event)
            backend.tick()
        state = backend.get_room_state(actor)
        assert state['phase'] == 'bidding'
        backend.place_bid(actor, dict(action='bid', generation=state['generation'], request_id=uuid4().hex,
            round_id=state['round']['id'], amount=5))
        sql('UPDATE auction_room SET paused=1 WHERE eventId=?', event)
        print(json.dumps(dict(round=state['round']['id'], accepted=5, balance=100)))
        return
    customer = sql("SELECT customerId FROM customer WHERE userid='Watchdog Customer'")[0][0]
    actor = dict(id=f'customer:{customer}', name='Watchdog Customer', is_admin=False)
    if action == 'unavailable':
        os.environ['APP_ENV'] = 'production'
        state = backend.get_room_state(actor)
        assert not state['available']
        assert state['me']['balance'] == 100
        assert sql('SELECT COUNT(*) FROM auction_award WHERE eventId=? AND customerId=?', event, customer) == [(0,)]
        try:
            backend.place_bid(actor, dict(action='bid', generation=state['generation'], request_id=uuid4().hex,
                round_id=state['round']['id'], amount=10))
        except AuctionError as error:
            assert error.code == 'unavailable'
        else:
            raise AssertionError('A stale scheduler must reject new bids')
        print(json.dumps(dict(stale_health_blocks_mutations=True)))
        return
    if action != 'verify':
        raise ValueError('Unknown fixture action')
    health.require_healthy()
    state = backend.get_room_state(actor)
    awards = sql('SELECT charge FROM auction_award WHERE eventId=? AND customerId=?', event, customer)
    assert awards == [(5,)], awards
    assert state['me']['balance'] == 95, state['me']['balance']
    assert state['paused'] is True
    print(json.dumps(dict(awards=1, charge=5, balance=95, paused=True, phase=state['phase'])))


if __name__ == '__main__':
    main()
