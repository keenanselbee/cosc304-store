"""One supervised renderer; bounded child processes never inherit SQL secrets."""
import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import json
import logging
import os
import re
import signal
import subprocess
import sys
from queue import Queue, Empty, Full
from threading import Event, Thread, Lock
import time

from gruk.auction import deed_queue as queue

CACHE_BYTES = 512 * 1024 * 1024
CACHE_FILES = 256
RENDER_TIMEOUT = 20
PRUNE_LOCK = Lock()


class RenderChild:
    """Reuse bounded public layout caches without giving the child SQL secrets."""
    def __init__(self):
        self.process = None
        self.reader = None
        self.jobs = 0

    def close(self):
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            self.process.stdin.close()
            self.reader.join(timeout=2)
            self.process.stdout.close()
            self.process = None

    def request(self, result, variant, output):
        if self.process is None or self.process.poll() is not None or self.jobs >= 256:
            self.close()
            self.replies = Queue(maxsize=1)
            self.process = subprocess.Popen([sys.executable, '-m', 'gruk.auction.deed_worker', 'child'],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1,
                env={key: value for key, value in os.environ.items()
                     if key in ('PATH', 'LANG', 'LC_ALL', 'PYTHONDONTWRITEBYTECODE')})
            def read():
                while True:
                    reply = self.process.stdout.readline(128)
                    try:
                        self.replies.put_nowait(reply.strip())
                    except Full:
                        return
                    if not reply:
                        return
            self.reader = Thread(target=read, daemon=True)
            self.reader.start()
            self.jobs = 0
        try:
            self.process.stdin.write(json.dumps(dict(result=result, variant=variant, output=str(output))) + '\n')
            self.process.stdin.flush()
            reply = self.replies.get(timeout=RENDER_TIMEOUT)
            if reply not in ('ok', 'deed_font', 'render_failed'):
                raise OSError('Renderer child exited without a result')
            self.jobs += 1
            return reply
        except Empty:
            self.close()
            raise subprocess.TimeoutExpired('deed renderer', RENDER_TIMEOUT) from None
        except OSError:
            self.close()
            raise


def prune():
    root = queue.cache_directory()
    files = []
    partial_bytes, partial_count = 0, 0
    for file in root.iterdir():
        try:
            stat = file.stat()
        except FileNotFoundError:
            continue  # Another child may have atomically published this partial.
        if re.fullmatch(r'[0-9a-f]{64}\.image', file.name):
            files.append((stat.st_mtime, stat.st_size, file))
        elif re.fullmatch(r'[0-9a-f-]{36}\.partial', file.name):
            if time.time() - stat.st_mtime > 60:
                file.unlink(missing_ok=True)
            else:
                partial_bytes += stat.st_size
                partial_count += 1
    total = partial_bytes + sum(size for _, size, _ in files)
    remaining = len(files) + partial_count
    # Reserve space for every allowed in-flight image and its atomic rename.
    for _, size, file in sorted(files):
        if total <= CACHE_BYTES - queue.MAX_WORKING * queue.MAX_BYTES and remaining <= CACHE_FILES - queue.MAX_WORKING:
            break
        file.unlink(missing_ok=True)
        total -= size
        remaining -= 1
    if total > CACHE_BYTES - queue.MAX_WORKING * queue.MAX_BYTES or remaining > CACHE_FILES - queue.MAX_WORKING:
        raise OSError('Deed cache is waiting for temporary-file recovery')


def render(job, child=None):
    if child is None:
        child = RenderChild()
        try:
            return render(job, child)
        finally:
            child.close()
    temporary = queue.cache_directory() / (job['token'] + '.partial')
    key = None
    try:
        result = queue.source(job)
        key = queue.render_key(result, job['variant'])
        with PRUNE_LOCK:
            prune()
        status = child.request(result, job['variant'], temporary)
        if status != 'ok':
            queue.finish(job, key, error=status)
        else:
            queue.finish(job, key, temporary)
    except subprocess.TimeoutExpired:
        queue.finish(job, key, error='render_timeout')
    except (ValueError, OSError):
        queue.finish(job, key, error='render_failed')
    finally:
        temporary.unlink(missing_ok=True)


def health():
    if time.time() - (queue.cache_directory() / '.heartbeat').stat().st_mtime > 35:
        raise RuntimeError('Deed renderer heartbeat expired')
    with queue.transaction() as cursor:
        cursor.execute('SELECT TOP (0) jobId FROM auction_deed_render')


def run(stop):
    from gruk.auction.scheduler import transient
    from gruk.deployment import check_production
    check_production(renderer=True)
    root = queue.cache_directory()
    root.mkdir(parents=True, exist_ok=True)
    queue.revision()
    next_recovery = 0
    children = [RenderChild() for _ in range(queue.MAX_WORKING)]
    try:
        with ThreadPoolExecutor(max_workers=len(children)) as pool:
            active = {}
            while not stop.is_set():
                try:
                    (root / '.heartbeat').touch()
                    for child, future in list(active.items()):
                        if future.done():
                            del active[child]
                            future.result()
                    if time.monotonic() >= next_recovery:
                        queue.recover_previews()
                        next_recovery = time.monotonic() + (.25 if active else 5)
                    idle = [child for child in children if child not in active]
                    for child, job in zip(idle, queue.claim_jobs(len(idle)) if idle else []):
                        active[child] = pool.submit(render, job, child)
                        next_recovery = min(next_recovery, time.monotonic() + .25)
                    if active:
                        # Wake promptly on completion without repeatedly asking
                        # SQL for work while another child is still rendering.
                        wait(active.values(), timeout=.25, return_when=FIRST_COMPLETED)
                    else:
                        stop.wait(.25)
                except Exception as error:
                    if not transient(error):
                        logging.error('Deed renderer stopped: %s', type(error).__name__)
                        raise RuntimeError('Deed renderer needs recovery') from None
                    logging.warning('Deed SQL temporarily unavailable; retrying')
                    stop.wait(2)
    finally:
        for child in children:
            child.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('run', 'health', 'child'))
    args = parser.parse_args()
    if args.action == 'health':
        health()
    elif args.action == 'child':
        from pathlib import Path
        from gruk.auction.contracts import AuctionError
        from gruk.auction.deeds import render_deed
        for line in sys.stdin:
            try:
                job = json.loads(line)
                data = render_deed(job['result'], variant=job['variant'])
                if len(data) > queue.MAX_BYTES:
                    raise ValueError('Oversized deed')
                with Path(job['output']).open('xb') as output:
                    output.write(data)
                print('ok', flush=True)
            except AuctionError as error:
                print(error.code if error.code == 'deed_font' else 'render_failed', flush=True)
            except (ValueError, OSError):
                print('render_failed', flush=True)
    else:
        stop = Event()
        for name in (signal.SIGTERM, signal.SIGINT):
            signal.signal(name, lambda *_: stop.set())
        run(stop)


if __name__ == '__main__':
    main()
