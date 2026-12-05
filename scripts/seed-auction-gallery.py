"""Synthetic owned history for the guarded disposable HTTP load probe."""
import json
import os
import re
import sys
from uuid import uuid4

sys.path.insert(0, '/app')
from gruk.database.connection import get_connection, close_connection

data = json.load(sys.stdin)
if not re.fullmatch(r'gruk-auction-check-[a-f0-9]{12}', os.getenv('GRUK_REHEARSAL_ID', '')):
    raise RuntimeError('Only a generated local rehearsal may seed gallery history')
assert re.fullmatch(r'[a-f0-9]{8}', data['run'])
assert 1 <= len(data['customers']) <= 36 and len(data['awards']) == 4
connection = get_connection()
cursor = None
try:
    cursor = connection.cursor()
    event = cursor.execute('SELECT eventId FROM auction_event WHERE isOpen=1').fetchone()[0]
    result = {}
    for customer in data['customers']:
        name, balance = cursor.execute('''SELECT c.userid,p.balance FROM customer c
            JOIN auction_participant p ON p.customerId=c.customerId
            WHERE c.customerId=? AND p.eventId=? AND c.isAdmin=0''', customer, event).fetchone()
        assert name.startswith('Probe ' + data['run'] + ' ')
        owned = []
        for award_id in data['awards']:
            item, grantor, snapshot = cursor.execute('''SELECT a.itemId,a.customerId,a.resultSnapshot
                FROM auction_award a JOIN customer c ON c.customerId=a.customerId
                WHERE a.awardId=? AND a.eventId=? AND c.isAdmin=1 AND a.source='admin_grant' ''', award_id, event).fetchone()
            award = dict(json.loads(snapshot), winner_id=f'customer:{customer}', winner_name=name,
                         deed_id='GRUK-' + uuid4().hex.upper(), request_id=uuid4().hex)
            award.pop('award_id', None)
            owned.append(cursor.execute('''INSERT INTO auction_award
                (eventId,itemId,customerId,ownerName,source,grantCustomerId,charge,awardedAt,deedId,resultSnapshot)
                OUTPUT INSERTED.awardId VALUES (?,?,?,?,'admin_grant',?,0,SYSUTCDATETIME(),?,?)''',
                event, item, customer, name, grantor, award['deed_id'], json.dumps(award)).fetchone()[0])
        assert cursor.execute('SELECT balance FROM auction_participant WHERE eventId=? AND customerId=?', event, customer).fetchone()[0] == balance
        result[str(customer)] = owned
    connection.commit()
    print(json.dumps(result))
except Exception:
    connection.rollback()
    raise
finally:
    close_connection(connection, cursor)
