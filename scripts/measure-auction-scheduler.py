"""Bounded local measurement around the unchanged production scheduler functions."""
import json
import os
import re
import sys
import time
sys.path.insert(0, '/app')
from gruk.auction import scheduler, sql_backend

if not re.fullmatch(r'gruk-auction-check-[a-f0-9]{12}', os.getenv('GRUK_REHEARSAL_ID', '')):
    raise RuntimeError('Only a generated local rehearsal can use this observer')
original_tick, original_advance = sql_backend.tick, sql_backend.advance
phase_due = []

def advance(cursor, room, now):
    deadline = room['deadline']
    if (deadline and now >= deadline and not room['paused']
            and room['phase'] in ('gathering', 'introduction', 'bidding', 'celebration', 'results')):
        phase_due.append(dict(phase=room['phase'], lag_ms=(now-deadline).total_seconds()*1000))
    return original_advance(cursor, room, now)

def tick():
    phase_due.clear()
    start = time.perf_counter()
    passed = False
    try:
        result = original_tick()
        passed = True
        return result
    finally:
        print(json.dumps(dict(epoch_ms=int(time.time()*1000), tick_ms=round((time.perf_counter()-start)*1000, 3),
                              passed=passed, phase_due=phase_due)), flush=True)

sql_backend.advance = advance
sql_backend.tick = tick
if __name__ == '__main__':
    scheduler.main()
