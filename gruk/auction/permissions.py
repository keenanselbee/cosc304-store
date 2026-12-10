"""Fixed SQL grants for the web and independently supervised scheduler."""


def grant_web(cursor):
    cursor.execute('GRANT INSERT,UPDATE ON dbo.auction_deed_render TO [gruk_app]')
    for table in ('auction_presence', 'auction_bid', 'auction_request_receipt', 'auction_award',
                  'auction_host_operation', 'auction_adjustment_batch', 'auction_adjustment_row', 'auction_patron_history'):
        cursor.execute(f'GRANT INSERT ON dbo.{table} TO [gruk_app]')
    for table in ('auction_room', 'auction_host_operation', 'auction_adjustment_batch', 'auction_adjustment_row'):
        cursor.execute(f'GRANT UPDATE ON dbo.{table} TO [gruk_app]')
    cursor.execute('GRANT DELETE ON dbo.auction_presence TO [gruk_app]')
    cursor.execute('GRANT UPDATE ON dbo.auction_presence (expiresAt) TO [gruk_app]')
    for table, columns in (
            ('auction_participant', 'balance,seat,isEligible,classDemoBonus'),
            ('auction_npc_participant', 'balance,isEligible'),
            ('auction_round', 'leaderId,leaderNpcId,leaderName,offer,bidDeadline,isCurrent'),
            ('auction_npc_round', 'lastBidAt,triggerBidId,pendingAmount,pendingDue')):
        cursor.execute(f'GRANT UPDATE ON dbo.{table} ({columns}) TO [gruk_app]')
    cursor.execute('GRANT UPDATE ON dbo.auction_patron_history (queuedTest) TO [gruk_app]')


def grant_scheduler(cursor):
    cursor.execute('GRANT SELECT,INSERT ON dbo.auction_deed_render TO [gruk_scheduler]')
    tables = ('schema_version', 'auction_event', 'auction_participant', 'auction_item',
              'auction_event_item', 'auction_item_line', 'auction_room', 'auction_presence',
              'auction_round', 'auction_bid', 'auction_award', 'auction_host_operation',
              'auction_adjustment_batch', 'auction_adjustment_row', 'auction_npc_participant',
              'auction_npc_round', 'auction_npc_cap', 'auction_scheduler_state', 'auction_patron_history', 'auction_patron_decision')
    for table in tables:
        cursor.execute(f'GRANT SELECT ON dbo.{table} TO [gruk_scheduler]')
    cursor.execute('GRANT SELECT ON dbo.customer (customerId,userid,isAdmin,isActive) TO [gruk_scheduler]')
    for table in ('auction_round', 'auction_bid', 'auction_award', 'auction_adjustment_batch',
                  'auction_adjustment_row', 'auction_npc_round', 'auction_npc_cap', 'auction_scheduler_state',
                  'auction_patron_history', 'auction_patron_decision', 'auction_npc_participant'):
        cursor.execute(f'GRANT INSERT ON dbo.{table} TO [gruk_scheduler]')
    for table in ('auction_round', 'auction_room', 'auction_npc_round', 'auction_scheduler_state',
                  'auction_adjustment_batch', 'auction_adjustment_row', 'auction_patron_history', 'auction_patron_decision'):
        cursor.execute(f'GRANT UPDATE ON dbo.{table} TO [gruk_scheduler]')
    for table, columns in (('auction_participant', 'balance,classDemoBonus'),
                           ('auction_npc_participant', 'balance,karrReadyAt,startingEars,isEligible'),
                           ('auction_host_operation', 'status,error,appliedAt')):
        cursor.execute(f'GRANT UPDATE ON dbo.{table} ({columns}) TO [gruk_scheduler]')
    cursor.execute('GRANT DELETE ON dbo.auction_presence TO [gruk_scheduler]')


def grant_renderer(cursor):
    for table in ('schema_version', 'auction_deed_render'):
        cursor.execute(f'GRANT SELECT ON dbo.{table} TO [gruk_renderer]')
    cursor.execute('''GRANT SELECT ON dbo.auction_award
        (awardId,customerId,deedId,resultSnapshot) TO [gruk_renderer]''')
    cursor.execute('GRANT INSERT,UPDATE ON dbo.auction_deed_render TO [gruk_renderer]')
