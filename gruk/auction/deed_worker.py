"""One supervised renderer; bounded child processes never inherit SQL secrets."""
import argparse
import json
import logging
import os
import re
import signal
import subprocess
import sys
from threading import Event
import time

from gruk.auction import deed_queue as queue

CACHE_BYTES = 256 * 1024 * 1024
CACHE_FILES = 256
RENDER_TIMEOUT = 20


def prune():
    root = queue.cache_directory()
    files = []
    partial_bytes, partial_count = 0, 0
    for file in root.iterdir():
        if re.fullmatch(r'[0-9a-f]{64}\.image', file.name):
            stat = file.stat()
            files.append((stat.st_mtime, stat.st_size, file))
        elif re.fullmatch(r'[0-9a-f-]{36}\.partial', file.name):
            stat = file.stat()
            if time.time() - stat.st_mtime > 60:
                file.unlink(missing_ok=True)
            else:
                partial_bytes += stat.st_size
                partial_count += 1
    total = partial_bytes + sum(size for _, size, _ in files)
    remaining = len(files) + partial_count
    # Reserve space for the largest allowed in-flight image and its atomic rename.
    for _, size, file in sorted(files):
        if total <= CACHE_BYTES - queue.MAX_BYTES and remaining < CACHE_FILES:
            break
        file.unlink(missing_ok=True)
        total -= size
        remaining -= 1
    if total > CACHE_BYTES - queue.MAX_BYTES or remaining >= CACHE_FILES:
        raise OSError('Deed cache is waiting for temporary-file recovery')


def render(job):
    temporary = queue.cache_directory() / (job['token'] + '.partial')
    key = None
    try:
        result = queue.source(job)
        key = queue.render_key(result, job['variant'])
        prune()
        child = subprocess.run([sys.executable, '-m', 'gruk.auction.deed_worker', 'child',
                                '--variant', job['variant'], '--output', str(temporary)],
            input=json.dumps(result), text=True, capture_output=True, timeout=RENDER_TIMEOUT,
            env={key: value for key, value in os.environ.items()
                 if key in ('PATH', 'LANG', 'LC_ALL', 'PYTHONDONTWRITEBYTECODE')})
        if child.returncode:
            queue.finish(job, key, error='deed_font' if child.stdout.strip() == 'deed_font' else 'render_failed')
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
    while not stop.is_set():
        try:
            (root / '.heartbeat').touch()
            if time.monotonic() >= next_recovery:
                queue.recover_previews()
                next_recovery = time.monotonic() + 5
            job = queue.claim()
            if job:
                render(job)
            else:
                stop.wait(.5)
        except Exception as error:
            if not transient(error):
                logging.error('Deed renderer stopped: %s', type(error).__name__)
                raise RuntimeError('Deed renderer needs recovery') from None
            logging.warning('Deed SQL temporarily unavailable; retrying')
            stop.wait(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('run', 'health', 'child'))
    parser.add_argument('--variant', choices=queue.VARIANTS)
    parser.add_argument('--output')
    args = parser.parse_args()
    if args.action == 'health':
        health()
    elif args.action == 'child':
        from pathlib import Path
        from gruk.auction.contracts import AuctionError
        from gruk.auction.deeds import render_deed
        try:
            data = render_deed(json.load(sys.stdin), variant=args.variant)
            if len(data) > queue.MAX_BYTES:
                raise ValueError('Oversized deed')
            with Path(args.output).open('xb') as output:
                output.write(data)
        except AuctionError as error:
            print(error.code if error.code == 'deed_font' else 'render_failed')
            raise SystemExit(1) from None
    else:
        stop = Event()
        for name in (signal.SIGTERM, signal.SIGINT):
            signal.signal(name, lambda *_: stop.set())
        run(stop)


if __name__ == '__main__':
    main()
