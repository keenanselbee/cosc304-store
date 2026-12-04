"""Read-only telemetry inside an explicitly generated disposable Compose project."""
import json
import os
import re
import resource
import sys
import time
sys.path.insert(0, '/app')
from gruk.database.connection import get_connection

if not re.fullmatch(r'gruk-auction-check-[a-f0-9]{12}', os.getenv('GRUK_REHEARSAL_ID', '')):
    raise RuntimeError('Only the generated local production rehearsal may be observed')
seconds = int(sys.argv[1])
if not 10 <= seconds <= 1800:
    raise ValueError('Use a bounded measurement window')
connection = get_connection(autocommit=True)
try:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        began = time.monotonic()
        cursor = connection.cursor()
        cursor.execute('''SET LOCK_TIMEOUT 2000; SET NOCOUNT ON;
            SELECT SYSUTCDATETIME() AS observedAt,r.phase,r.deadline,h.heartbeatAt,
                DATEDIFF_BIG(millisecond,h.heartbeatAt,SYSUTCDATETIME()) AS heartbeatAgeMs
            FROM auction_room r JOIN auction_event e ON e.eventId=r.eventId
            LEFT JOIN auction_scheduler_state h ON h.eventId=r.eventId WHERE e.isOpen=1;
            SELECT SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN status='working' THEN 1 ELSE 0 END) AS working,
                SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) AS failed,
                MAX(CASE WHEN status IN ('pending','working') THEN DATEDIFF_BIG(millisecond,createdAt,SYSUTCDATETIME()) ELSE 0 END) AS oldestMs
                FROM auction_deed_render;
            SELECT COUNT(*) AS waiting,COALESCE(MAX(wait_time),0) AS maxObservedWaitMs
                FROM sys.dm_exec_requests WHERE database_id=DB_ID() AND session_id<>@@SPID AND wait_type LIKE 'LCK%';
            SELECT cntr_value AS batchRequests FROM sys.dm_os_performance_counters
                WHERE counter_name='Batch Requests/sec' AND RTRIM(object_name) LIKE '%:SQL Statistics';
            SELECT COALESCE(SUM(execution_count),0) AS cachedStatementExecutions
                FROM sys.dm_exec_query_stats q CROSS APPLY sys.dm_exec_plan_attributes(q.plan_handle) p
                WHERE p.attribute='dbid' AND TRY_CONVERT(int,p.value)=DB_ID();
            SELECT COALESCE(wait_type,'running') AS waitType,COUNT(*) AS requests,
                MAX(wait_time) AS maxWaitMs FROM sys.dm_exec_requests
                WHERE database_id=DB_ID() AND session_id<>@@SPID GROUP BY wait_type;
            SELECT SUM(num_of_writes) AS writes,SUM(io_stall_write_ms) AS writeWaitMs,
                SUM(num_of_bytes_written) AS writtenBytes
                FROM sys.dm_io_virtual_file_stats(DB_ID(),NULL);''')
        result = {}
        for index, name in enumerate(('room', 'deeds', 'locks', 'sql_batches', 'cached_sql_statements')):
            if index:
                cursor.nextset()
            row = cursor.fetchone()
            result[name] = dict(zip((column[0] for column in cursor.description), row)) if row else None
        cursor.nextset()
        columns = [column[0] for column in cursor.description]
        result['waits'] = [dict(zip(columns, row)) for row in cursor.fetchall()]
        cursor.nextset()
        result['file_io'] = dict(zip((column[0] for column in cursor.description), cursor.fetchone()))
        result['query_ms'] = round((time.monotonic() - began) * 1000, 2)
        result['observer_cpu_seconds'] = time.process_time()
        result['observer_max_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        cursor.close()
        print(json.dumps(result, default=str), flush=True)
        time.sleep(max(0, .5 - (time.monotonic() - began)))
finally:
    connection.close()
