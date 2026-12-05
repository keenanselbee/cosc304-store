"""Read timing distributions from the generated rehearsal after traffic stops."""
import json
import os
import re
import sys
sys.path.insert(0, '/app')
from gruk.database.connection import get_connection
if not re.fullmatch(r'gruk-auction-check-[a-f0-9]{12}', os.getenv('GRUK_REHEARSAL_ID', '')):
    raise RuntimeError('Use a generated disposable rehearsal')

def summary(values):
    values = sorted(values)
    return dict(count=len(values), p95_ms=values[(len(values)*95+99)//100-1] if values else None,
                max_ms=max(values) if values else None)

connection = get_connection(autocommit=True)
try:
    deeds = {}
    for variant, delay, attempts, size in connection.execute('''SELECT variant,
            DATEDIFF_BIG(millisecond,createdAt,updatedAt),attempts,byteCount
            FROM auction_deed_render WHERE status='ready' '''):
        deeds.setdefault(variant, []).append(delay)
    patron = [row[0] for row in connection.execute('''SELECT
        DATEDIFF_BIG(millisecond,startsAt,grantedAt) FROM auction_patron_decision WHERE status='granted' ''')]
    jobs = {status: count for status, count in connection.execute('SELECT status,COUNT(*) FROM auction_deed_render GROUP BY status')}
    print(json.dumps(dict(scope='Read-only post-run SQL timing aggregates; no customer identities or patron amounts',
                          deed_creation_to_ready={kind: summary(values) for kind, values in deeds.items()},
                          patron_due_to_granted=summary(patron), final_job_status=jobs)))
finally:
    connection.close()
