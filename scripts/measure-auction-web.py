"""Timing-only Gunicorn hooks for generated local capacity checks."""
import json
import os
import re
import sys
import time
import traceback


def post_worker_init(worker):
    if not re.fullmatch(r'gruk-auction-check-[a-f0-9]{12}', os.getenv('GRUK_REHEARSAL_ID', '')):
        raise RuntimeError('Web timing requires a generated rehearsal')
    from gruk.gunicorn_conf import post_worker_init as prepare_pool
    prepare_pool(worker)
    enqueue, handle, request = worker.enqueue_req, worker.handle, worker.handle_request
    worker.last_stack = 0

    def timed_enqueue(connection):
        connection.enqueued_at = time.monotonic()
        return enqueue(connection)

    def timed_handle(connection):
        connection.handled_at = time.monotonic()
        return handle(connection)

    def timed_request(req, connection):
        started, cpu = time.monotonic(), time.thread_time()
        if (connection.handled_at-connection.enqueued_at > .25
                and started-worker.last_stack > 2):
            worker.last_stack = started
            # Function locations only: never capture request locals/cookies.
            stacks = {str(thread): [f'{row.filename}:{row.lineno}:{row.name}'
                for row in traceback.extract_stack(frame)[-8:]]
                for thread, frame in sys._current_frames().items()}
            print(json.dumps(dict(epoch_ms=time.time()*1000, route='thread_stacks',
                pid=os.getpid(), stacks=stacks)), flush=True)
        try:
            return request(req, connection)
        finally:
            print(json.dumps(dict(epoch_ms=time.time()*1000, route=req.path, pid=os.getpid(),
                queue_ms=(connection.handled_at-connection.enqueued_at)*1000,
                parse_ms=(started-connection.handled_at)*1000,
                application_ms=(time.monotonic()-started)*1000,
                cpu_ms=(time.thread_time()-cpu)*1000)), flush=True)

    worker.enqueue_req, worker.handle, worker.handle_request = timed_enqueue, timed_handle, timed_request
