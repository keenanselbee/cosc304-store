"""Real disposable SQL: render recovery cannot change money or ownership."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from flask import g, session
from PIL import Image
from app import app
from auction_sql_fixture import SqlFixture
from gruk.auction import deed_queue as queue, deed_worker as worker, sql_backend as backend
from gruk.auction.contracts import AuctionError


class DeedQueueTests(unittest.TestCase):
    def setUp(self):
        self.fixture = SqlFixture(os.environ['DB_NAME'])
        self.addCleanup(self.fixture.close)
        self.core = self.fixture.core
        self.cache = TemporaryDirectory()
        self.addCleanup(self.cache.cleanup)
        env = patch.dict(os.environ, DEED_CACHE_DIR=self.cache.name)
        env.start(); self.addCleanup(env.stop)
        self.addCleanup(lambda: self.core.sql('DELETE FROM auction_deed_render WHERE awardId IS NULL'))

    def win(self):
        round_id = self.core.open_round()
        self.core.bid(self.core.alice, 5, round_id)
        self.core.close_bidding(); backend.tick()
        return backend.owned_deed(self.core.alice, round_id)

    def queued(self, result, variant):
        with self.assertRaises(AuctionError) as raised:
            queue.image(result, variant=variant)
        self.assertEqual((raised.exception.status, raised.exception.code), (503, 'deed_busy'))

    def test_all_variants_render_from_saved_award_without_money_changes(self):
        result = self.win()
        before = self.core.snapshot()
        self.assertEqual(self.core.sql('SELECT variant,status FROM auction_deed_render'), [('preview', 'pending')])
        for variant, size, format_name in [('preview', (512, 768), 'WEBP'),
                                           ('display', (2048, 3072), 'WEBP'), ('png', (2048, 3072), 'PNG')]:
            self.queued(result, variant)
            job = queue.claim(); self.assertEqual(job['variant'], variant)
            worker.render(job)
            with queue.image(result, variant=variant) as source, Image.open(source) as image:
                self.assertEqual((image.size, image.format), (size, format_name))
                if variant == 'png':
                    self.assertIn('paid: 5', image.info['Description'])
                    self.assertIn(result['winner_name'], image.info['Description'])
        self.assertEqual(self.core.snapshot(), before)

    def test_parallel_requests_claim_one_job_and_expired_worker_cannot_publish(self):
        result = self.win()
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda _: self.queued(result, 'preview'), range(8)))
            jobs = [job for batch in pool.map(lambda _: queue.claim_jobs(2), range(8)) for job in batch]
        self.assertEqual(len(jobs), 1)
        old = jobs[0]
        self.core.sql('UPDATE auction_deed_render SET leaseExpiresAt=DATEADD(second,-1,SYSUTCDATETIME())')
        current = queue.claim()
        self.assertNotEqual(old['token'], current['token'])
        partial = Path(self.cache.name) / 'fixture.partial'; partial.write_bytes(b'not published')
        key = queue.render_key(result, 'preview')
        self.assertFalse(queue.finish(old, key, partial))
        self.assertFalse(queue.artifact(key).exists())
        worker.render(current)
        with queue.image(result, variant='preview') as image:
            self.assertGreater(len(image.read()), 1000)

    def test_missing_cache_and_new_style_requeue_without_new_award(self):
        result = self.win(); worker.render(queue.claim())
        before = self.core.snapshot()
        queue.artifact(queue.render_key(result, 'preview')).unlink()
        self.queued(result, 'preview'); worker.render(queue.claim())
        with patch.object(queue, 'revision', return_value='new-renderer-source'):
            self.queued(result, 'preview'); worker.render(queue.claim())
            with queue.image(result, variant='preview') as image:
                self.assertGreater(len(image.read()), 1000)
        self.assertEqual(self.core.snapshot(), before)
        self.assertEqual(self.core.sql('SELECT COUNT(*) FROM auction_deed_render'), [(1,)])

    def test_parallel_claims_respect_global_slots_and_expired_slot_is_fenced(self):
        for _ in range(queue.MAX_WORKING + 2):
            backend.perform_action(self.core.admin, self.core.payload('grant_item', slug='thundergrumble'))
        with ThreadPoolExecutor(max_workers=8) as pool:
            jobs = [job for batch in pool.map(lambda _: queue.claim_jobs(2), range(8)) for job in batch]
        self.assertEqual(len(jobs), queue.MAX_WORKING)
        self.assertEqual(len({job['token'] for job in jobs}), queue.MAX_WORKING)
        self.assertEqual([queue.source(job)['award_id'] for job in jobs], [job['award_id'] for job in jobs])
        self.assertIsNone(queue.claim())
        old = jobs[0]
        self.core.sql('UPDATE auction_deed_render SET leaseExpiresAt=DATEADD(second,-1,SYSUTCDATETIME()) WHERE jobId=?', old['id'])
        replacement = queue.claim()
        self.assertNotEqual(replacement['token'], old['token'])
        self.assertEqual(self.core.sql("SELECT COUNT(*) FROM auction_deed_render WHERE status='working'"), [(queue.MAX_WORKING,)])
        self.assertFalse(queue.finish(old, '0' * 64, error='render_failed'))

    def test_warm_child_preserves_distinct_owner_metadata_and_recovers_after_timeout(self):
        first = self.win()
        child = worker.RenderChild()
        self.addCleanup(child.close)
        original = subprocess.Popen
        processes = []
        def hung(*args, **kwargs):
            process = original([worker.sys.executable, '-c', 'import sys,time; sys.stdin.readline(); time.sleep(60)'], **kwargs)
            processes.append(process)
            return process
        with patch.object(worker.subprocess, 'Popen', side_effect=hung), patch.object(worker, 'RENDER_TIMEOUT', .1):
            with self.assertRaises(subprocess.TimeoutExpired):
                child.request(first, 'png', Path(self.cache.name) / 'timeout.png')
        self.assertIsNotNone(processes[0].poll())
        self.assertFalse(child.reader.is_alive())
        self.assertIsNone(child.process)
        pid = None
        owner_regions = []
        for index, owner in enumerate(('Saved Alice', 'Saved Bob')):
            result = dict(first, winner_name=owner, deed_id=f'GRUK-{index:032d}')
            output = Path(self.cache.name) / f'owner-{index}.png'
            self.assertEqual(child.request(result, 'png', output), 'ok')
            if pid is not None:
                self.assertEqual(child.process.pid, pid)
            pid = child.process.pid
            with Image.open(output) as image:
                self.assertIn('owner: ' + owner, image.info['Description'])
                self.assertNotIn('owner: ' + ('Saved Bob' if index == 0 else 'Saved Alice'), image.info['Description'])
                owner_regions.append(image.crop((784, 1074, 1858, 1204)).tobytes())
        self.assertNotEqual(*owner_regions)

    def test_completed_render_publishes_while_gallery_admission_is_busy(self):
        result = self.win()
        job = queue.claim()
        key = queue.render_key(result, 'preview')
        before = self.core.snapshot()
        partials = [Path(self.cache.name) / f'fixture-{index}.partial' for index in range(2)]
        for partial in partials:
            partial.write_bytes(b'finished image')
        with queue.transaction() as cursor:
            self.assertTrue(queue.lock(cursor))
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = [pool.submit(queue.finish, job, key, partial) for partial in partials]
                self.assertEqual(sorted(task.result(timeout=5) for task in results), [False, True])
        self.assertEqual(self.core.sql('SELECT status,attempts FROM auction_deed_render'), [('ready', 1)])
        self.assertEqual(queue.artifact(key).read_bytes(), b'finished image')
        self.assertEqual(self.core.snapshot(), before)

    def test_timeout_attempts_are_bounded_and_manual_retry_waits(self):
        result = self.win()
        with patch.object(worker.RenderChild, 'request', side_effect=subprocess.TimeoutExpired('renderer', 20)):
            for _ in range(3):
                worker.render(queue.claim())
        self.assertIsNone(queue.claim())
        self.assertEqual(self.core.sql('SELECT status,attempts,errorCode FROM auction_deed_render'), [('failed', 3, 'render_timeout')])
        self.queued(result, 'preview')
        self.assertIsNone(queue.claim())
        self.core.sql('UPDATE auction_deed_render SET updatedAt=DATEADD(second,-61,SYSUTCDATETIME())')
        self.queued(result, 'preview')
        self.assertIsNotNone(queue.claim())

    def test_full_queue_and_busy_admission_do_not_hold_settlement_and_recover(self):
        with patch.object(queue, 'MAX_PENDING', 0):
            result = self.win()
            self.assertEqual(self.core.sql('SELECT COUNT(*) FROM auction_deed_render'), [(0,)])
            self.assertEqual(result['charge'], 5)
            self.queued(result, 'png')
        before = self.core.snapshot()
        queue.recover_previews(); queue.recover_previews()
        self.assertEqual(self.core.sql('SELECT COUNT(*) FROM auction_deed_render'), [(1,)])
        with queue.transaction() as cursor:
            self.assertTrue(queue.lock(cursor))
            with ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(self.queued, result, 'png').result(timeout=5)
        self.assertEqual(self.core.snapshot(), before)

    def test_source_failure_before_key_is_computed_still_requires_cooldown(self):
        result = self.win()
        with patch.object(queue, 'source', side_effect=ValueError('invalid source')):
            for _ in range(3):
                worker.render(queue.claim())
        self.queued(result, 'preview')
        self.assertIsNone(queue.claim())
        self.assertEqual(self.core.sql('SELECT attempts,status,renderKey FROM auction_deed_render'), [(3, 'failed', None)])

    def test_actual_queue_cap_keeps_all_gifts_and_recovers_overflow(self):
        for _ in range(queue.MAX_PENDING + 3):
            backend.perform_action(self.core.admin, self.core.payload('grant_item', slug='thundergrumble'))
        self.assertEqual(self.core.sql('SELECT COUNT(*) FROM auction_deed_render'), [(queue.MAX_PENDING,)])
        before = self.core.snapshot()
        self.assertEqual(len(backend.get_winnings(self.core.admin)), min(100, queue.MAX_PENDING + 3))
        worker.render(queue.claim())
        queue.recover_previews()
        self.assertEqual(self.core.sql("SELECT COUNT(*) FROM auction_deed_render WHERE status IN ('pending','working')"), [(queue.MAX_PENDING,)])
        self.assertEqual(self.core.snapshot(), before)

    def test_preview_job_and_award_roll_back_together(self):
        round_id = self.core.open_round(); self.core.bid(self.core.alice, 5, round_id)
        self.core.close_bidding()
        before = self.core.snapshot()
        with self.fixture.fail_statement('INSERT INTO auction_deed_render', after=True), self.assertRaises(RuntimeError):
            backend.tick()
        self.assertEqual(self.core.snapshot(), before)
        self.assertEqual(self.core.sql('SELECT COUNT(*) FROM auction_deed_render'), [(0,)])
        backend.tick(); backend.tick()
        self.assertEqual(self.core.sql('SELECT COUNT(*) FROM auction_deed_render'), [(1,)])

    def test_host_sample_has_no_award_and_worker_child_gets_no_credentials(self):
        before = self.core.snapshot()
        with queue.transaction() as cursor:
            queue.admit(cursor, None, 'preview')
        run = subprocess.Popen
        def checked(*args, **kwargs):
            self.assertFalse(any('PASSWORD' in key or key.startswith('DB_') for key in kwargs['env']))
            return run(*args, **kwargs)
        with patch.object(worker.subprocess, 'Popen', side_effect=checked):
            worker.render(queue.claim())
        with queue.image(queue.sample_result(), variant='preview', sample=True) as image:
            self.assertGreater(len(image.read()), 1000)
        self.assertEqual(self.core.snapshot(), before)

    def test_cache_and_partial_file_eviction_preserve_source_and_ignore_other_paths(self):
        root = Path(self.cache.name)
        for number in range(5):
            (root / (f'{number:064x}' + '.image')).write_bytes(b'cache')
        keep = root / 'keep.txt'; keep.write_text('not a derived image')
        partial = root / ('00000000-0000-0000-0000-000000000000.partial')
        partial.write_bytes(b'interrupted'); os.utime(partial, (0, 0))
        with patch.object(worker, 'CACHE_FILES', queue.MAX_WORKING + 1):
            worker.prune()
        self.assertEqual(len(list(root.glob('*.image'))), 1)
        self.assertTrue(keep.exists()); self.assertFalse(partial.exists())
        with self.assertRaises(ValueError):
            queue.artifact('../outside')

    def test_recent_orphan_bytes_count_against_disk_budget_until_recovery(self):
        root = Path(self.cache.name)
        partial = root / '00000000-0000-0000-0000-000000000000.partial'
        partial.write_bytes(b'recent incomplete render')
        with patch.object(worker, 'CACHE_BYTES', queue.MAX_WORKING * queue.MAX_BYTES + 5):
            with self.assertRaises(OSError):
                worker.prune()
            self.assertTrue(partial.exists())
            os.utime(partial, (0, 0))
            worker.prune()
            self.assertFalse(partial.exists())

    def test_cached_http_images_still_check_current_account_and_never_inline_render(self):
        result = self.win(); worker.render(queue.claim())
        path = f'/auction/live/awards/{result["award_id"]}/deed.webp'
        def get(actor):
            with app.test_request_context(path, base_url='https://localhost'):
                session['csrf_token'] = 'queue-tests'
                g.store_user = (dict(id=int(actor['id'].split(':')[1]), username=actor['name'],
                                    is_admin=actor['is_admin']) if actor else None)
                response = app.full_dispatch_request(); response.direct_passthrough = False
                response.get_data(); response.close()
                return response
        with patch.dict(app.config, AUCTION_BACKEND='sql', PRODUCTION=True, RATE_LIMIT_ENABLED=False), \
                patch.dict(app.extensions, auction_backend=backend), \
                patch('gruk.routes.auction_live.limit'), patch('gruk.routes.auction_live.render_deed') as inline:
            for actor, expected in [(self.core.alice, 200), (self.core.bob, 404), (None, 401), (self.core.alice, 200)]:
                response = get(actor)
                self.assertEqual(response.status_code, expected)
                self.assertEqual(response.headers['Cache-Control'], 'no-store')
            inline.assert_not_called()
