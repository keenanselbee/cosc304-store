"""Early SQL contention probe on generated disposable data, not release capacity proof.

Exercises one state read/second/customer, one presence heartbeat/five seconds,
one human bid/second and four scheduler ticks/second. This bypasses HTTP, browser
rendering, production permissions and request limits; run the full stack acceptance
separately. No existing database is migrated or reset.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
from pathlib import Path
import secrets
import sys
from threading import Lock
import time
from uuid import uuid4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--customers', type=int, choices=(50, 100), default=100)
    parser.add_argument('--seconds', type=int, default=30)
    parser.add_argument('--npcs', action='store_true', help='Include saved Hard NPC policy, round funding and scheduler work')
    parser.add_argument('--workers', type=int, default=2,
                        help='Threads in this probe process; production uses two threads per web worker')
    parser.add_argument('--profile', action='store_true', help='Measure connection/query/commit time without logging parameters')
    parser.add_argument('--host', action='store_true', help='Include host state/presence reads and private control previews')
    parser.add_argument('--history-batches', type=int, default=0, help='Prepare up to 30 recorded grants to exercise host history')
    args = parser.parse_args()
    if not 10 <= args.seconds <= 60 or not 1 <= args.workers <= 32:
        parser.error('Use 10–60 seconds and 1–32 probe workers')
    if not 0 <= args.history_batches <= 30 or args.history_batches and not args.host:
        parser.error('Use 0–30 history batches with --host')
    if os.getenv('APP_ENV', 'development') != 'development':
        raise RuntimeError('Run the SQL probe in development, never on the live server')
    database = 'test_probe_' + uuid4().hex
    os.environ.update(DB_NAME=database, GRUK_PASSWORD=secrets.token_urlsafe(32))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from gruk.database.connection import get_connection
    from gruk.database.setup import setup_database
    from gruk.database.auction import HOST_STARTING_EARS
    from gruk.auction import sql_backend as backend

    try:
        setup_database(database)
        connection = get_connection()
        try:
            event = connection.execute('SELECT eventId FROM auction_event WHERE isOpen=1').fetchone()[0]
            host_id = connection.execute("SELECT customerId FROM customer WHERE userid='gruk' AND isAdmin=1").fetchone()[0]
            host = dict(id=f'customer:{host_id}')
            if args.host:
                connection.execute('''INSERT INTO auction_participant
                    (eventId,customerId,elfCount,startingEars,balance,seat) VALUES (?,?,'lost-count',?,?,-1)''',
                    event, host_id, HOST_STARTING_EARS, HOST_STARTING_EARS)
            actors = []
            for index in range(args.customers):
                customer = connection.execute('''INSERT INTO customer(userid,isAdmin,isActive)
                    OUTPUT INSERTED.customerId VALUES (?,0,1)''', f'Probe Customer {index}').fetchone()[0]
                connection.execute('''INSERT INTO auction_participant
                    (eventId,customerId,elfCount,startingEars,balance,seat) VALUES (?,?,'lost-count',1000,1000,?)''',
                                   event, customer, 7 + index)
                connection.execute('''INSERT INTO auction_presence(eventId,customerId,sessionHash,tabId,expiresAt)
                    VALUES (?,?,?, ?,DATEADD(second,15,SYSUTCDATETIME()))''', event, customer, 'a' * 64, f'probe-tab-{index}')
                actors.append(dict(id=f'customer:{customer}'))
            rules = dict(backend.BASIC_SETTINGS, bid_seconds=60, bid_max_seconds=120)
            if args.npcs:
                rules.update(difficulty='hard', crowd_scaling=True, npc_round_funding=True)
            connection.execute('UPDATE auction_room SET settings=? WHERE eventId=?', backend.encode(rules), event)
            connection.commit()
        finally:
            connection.close()
        if args.host:
            backend.update_presence(host, dict(tab_id='probe-host-tab', visible=True, generation=1), 'b' * 64)
            for index in range(args.history_batches):
                token = backend.get_room_state(host)['admin']['balance_preview']['customers']['token']
                backend.adjust_auction_balances(host, dict(action='adjust_balances', generation=1,
                    request_id=f'probe-history-{index:08d}', mode='grant', scope='customers', amount=1,
                    reason='Disposable probe history', recipient_token=token))
        with backend.transaction(True) as (cursor, room, now):
            cursor.execute('UPDATE auction_presence SET expiresAt=DATEADD(second,15,SYSUTCDATETIME()) WHERE eventId=?', event)
            backend.new_round(cursor, room, now)
            cursor.execute('UPDATE auction_room SET deadline=DATEADD(second,-1,SYSUTCDATETIME()) WHERE eventId=?', event)
        backend.tick()
        round_id = backend.get_room_state(actors[0])['round']['id']
        samples, errors, guard = {}, {}, Lock()
        profile = {}
        if args.profile:
            connect = backend.get_connection

            def timed(label, call, *values):
                began = time.monotonic()
                try:
                    return call(*values)
                finally:
                    elapsed = time.monotonic() - began
                    with guard:
                        profile.setdefault(label, []).append(elapsed)

            class Cursor:
                def __init__(self, cursor):
                    self.cursor = cursor
                    self.label = 'query'

                def execute(self, sql, *values):
                    self.label = ' '.join(sql.split())[:100]
                    timed(self.label, self.cursor.execute, sql, *values)
                    return self

                def __iter__(self):
                    began = time.monotonic()
                    try:
                        yield from self.cursor
                    finally:
                        with guard:
                            profile.setdefault('iterate: ' + self.label, []).append(time.monotonic() - began)

                def fetchone(self):
                    return timed('fetchone: ' + self.label, self.cursor.fetchone)

                def __getattr__(self, name):
                    return getattr(self.cursor, name)

            class Connection:
                def __init__(self):
                    self.connection = timed('connect', connect)

                def cursor(self):
                    return Cursor(timed('cursor', self.connection.cursor))

                def commit(self):
                    return timed('commit', self.connection.commit)

                def rollback(self):
                    return timed('rollback', self.connection.rollback)

                def close(self):
                    return timed('close', self.connection.close)

            backend.get_connection = Connection
        print('Starting measured SQL work after disposable fixture setup.', flush=True)
        start = time.monotonic()

        def operation(kind, index, due):
            began = time.monotonic()
            failure = None
            try:
                if kind == 'state':
                    backend.get_room_state(actors[index])
                elif kind == 'host_state':
                    backend.get_room_state(host)
                elif kind == 'host_presence':
                    backend.update_presence(host, dict(tab_id='probe-host-tab', visible=True, generation=1), 'b' * 64)
                elif kind == 'presence':
                    backend.update_presence(actors[index], dict(tab_id=f'probe-tab-{index}', visible=True, generation=1), 'a' * 64)
                elif kind == 'bid':
                    backend.place_bid(actors[index % len(actors)], dict(action='bid', generation=1, round_id=round_id,
                        request_id=f'probe-bid-{index:08d}', amount=5 * (index + 1)))
                else:
                    backend.tick()
            except Exception as error:
                # Report error classes/codes only, never credentials or connection strings.
                failure = getattr(error, 'code', type(error).__name__)
            finished = time.monotonic()
            with guard:
                samples.setdefault(kind, []).append((finished - began, finished - due))
                if failure:
                    errors[f'{kind}:{failure}'] = errors.get(f'{kind}:{failure}', 0) + 1

        schedule = []
        for second in range(args.seconds):
            if args.host:
                schedule.append((second + 0.25, 'host_state', 0))
                if second % 5 == 0:
                    schedule.append((second + 0.75, 'host_presence', 0))
            for index in range(args.customers):
                schedule.append((second + index / args.customers, 'state', index))
                if second % 5 == 0:
                    schedule.append((second + (index + 0.5) / args.customers, 'presence', index))
            # Give the crowded-room opening opportunity time to occur, then
            # apply the same sustained human traffic. Otherwise 1 Hz human
            # bids suppress every automatic offer through its response delay.
            if not args.npcs or second >= 3:
                schedule.append((second + 0.5, 'bid', second))
            for tick in range(4):
                schedule.append((second + tick / 4, 'tick', tick))
        schedule.sort()
        maximum_pending = dropped = 0
        pending = set()
        with ThreadPoolExecutor(max_workers=args.workers) as workers:
            for offset, kind, index in schedule:
                due = start + offset
                delay = due - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                pending = {future for future in pending if not future.done()}
                maximum_pending = max(maximum_pending, len(pending))
                if len(pending) >= args.customers * 2:
                    dropped += 1
                else:
                    pending.add(workers.submit(operation, kind, index, due))

        def summary(rows):
            ordered = sorted(value * 1000 for value, _ in rows)
            scheduled = sorted(value * 1000 for _, value in rows)
            percentile = math.ceil(len(rows) * 0.95) - 1
            return dict(count=len(rows), p95_ms=round(ordered[percentile], 1), max_ms=round(ordered[-1], 1),
                        scheduled_p95_ms=round(scheduled[percentile], 1))

        report = dict(scope='direct SQL only; not HTTP/browser/production capacity', customers=args.customers,
                      host_polling=args.host, history_batches=args.history_batches, npc_policy=args.npcs,
                      seconds=args.seconds, probe_workers=args.workers, elapsed_seconds=round(time.monotonic()-start, 2),
                      maximum_pending=maximum_pending, dropped=dropped, errors=errors,
                      operations={kind: summary(rows) for kind, rows in samples.items()})
        connection = get_connection()
        try:
            report['npc_bids'] = connection.execute('SELECT COUNT(*) FROM auction_bid WHERE eventId=? AND npcId IS NOT NULL', event).fetchone()[0]
            report['npc_funding_rows'] = connection.execute('''SELECT COUNT(*) FROM auction_adjustment_row r
                JOIN auction_adjustment_batch b ON b.batchId=r.batchId WHERE b.eventId=? AND b.source='npc_funding' ''', event).fetchone()[0]
        finally:
            connection.close()
        if args.profile:
            report['profile'] = {label: dict(count=len(values), total_ms=round(sum(values)*1000, 1),
                p95_ms=round(sorted(values)[math.ceil(len(values)*0.95)-1]*1000, 1))
                for label, values in sorted(profile.items(), key=lambda pair: -sum(pair[1]))}
        print(json.dumps(report, indent=2), flush=True)
        if errors or dropped:
            raise SystemExit(1)
    finally:
        connection = get_connection('master', autocommit=True)
        try:
            if connection.execute('SELECT DB_ID(?)', database).fetchone()[0] is not None:
                connection.execute(f'ALTER DATABASE [{database}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE')
                connection.execute(f'DROP DATABASE [{database}]')
        finally:
            connection.close()
        print('Disposable SQL probe database removed.', flush=True)


if __name__ == '__main__':
    main()
