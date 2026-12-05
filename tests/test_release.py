"""Release failure handling must preserve data and refuse incompatible rollback."""
import importlib.util
from argparse import Namespace
import json
from pathlib import Path
import tempfile
import subprocess
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location('release_server', Path(__file__).resolve().parents[1] / 'scripts/release-server.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)
client_spec = importlib.util.spec_from_file_location('release_client', Path(__file__).resolve().parents[1] / 'scripts/release.py')
client = importlib.util.module_from_spec(client_spec)
client_spec.loader.exec_module(client)


class ReleaseTests(unittest.TestCase):
    def test_catalogue_browsing_does_not_interrupt_entry_dialogue(self):
        stage = {'value': 'idle'}
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                route = urllib.parse.urlsplit(self.path)
                self.send_response(302 if route.path == '/auction' else 200)
                self.end_headers()
                if route.path in ('/', '/listprod'):
                    stage['value'] = 'idle'
                    category = urllib.parse.parse_qs(route.query).get('category', [''])[0]
                    ids = release.SHOP_PRODUCTS[category] if category else set().union(*release.SHOP_PRODUCTS.values())
                    self.wfile.write(('<dialog id="auction-name-dialog" data-csrf="test-token">'
                        '<input id="auction-password"></dialog>' + ''.join(
                        f'<a href="/product?id={number}">Item</a>' for number in ids)).encode())

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                if self.headers.get('X-CSRF-Token') != 'test-token':
                    status = 403
                elif payload['action'] == 'name':
                    status = 422 if stage['value'] == 'name' else 409
                else:
                    stage['value'] = 'name' if payload['action'] == 'count' else payload['action']
                    status = 200
                self.send_response(status)
                self.end_headers()

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            release.smoke(f'http://127.0.0.1:{server.server_port}')
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_shop_release_check_covers_all_fifteen_products_and_category_filters(self):
        def request(path):
            category = urllib.parse.parse_qs(urllib.parse.urlsplit(path).query).get('category', [''])[0]
            ids = release.SHOP_PRODUCTS[category] if category else set().union(*release.SHOP_PRODUCTS.values())
            return ''.join(f'<a href="/product?id={number}">Item</a>' for number in ids).encode()
        release.check_shop_catalogue(request)
        with self.assertRaisesRegex(RuntimeError, 'Shop catalogue mismatch for All'):
            release.check_shop_catalogue(lambda path: b'<a href="/product?id=1">Only one</a>')
        with self.assertRaisesRegex(RuntimeError, 'Magic & Curios'):
            release.check_shop_catalogue(lambda path: b'No matches' if 'Magic' in path else request(path))

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.old = dict(id='old', image='old-image', schema=4)
        self.target = dict(id='new', image='new-image', schema=4)
        self.server = release.Server.__new__(release.Server)
        self.server.root = self.root
        self.server.state_path = self.root / 'state.json'
        self.server.private = True
        self.server.auction = False
        self.server.current = Mock(return_value=dict(current=self.old, previous=None, pending=None))
        self.server.container = Mock(side_effect=lambda service, **kw: 'app-id' if service == 'app' else None)
        for name in ('compose', 'start', 'check'):
            setattr(self.server, name, Mock())
        self.server.schema = Mock(return_value=4)
        self.server.backup = Mock(return_value='verified.bak')
        self.runner = patch.object(release, 'run', return_value='old-image').start()
        self.addCleanup(patch.stopall)

    def test_failed_health_restores_previous_image_without_restoring_database(self):
        self.server.check.side_effect = RuntimeError('bad health')
        with self.assertRaisesRegex(RuntimeError, 'bad health'):
            self.server.activate(self.target)
        self.assertEqual([call.args[0] for call in self.server.start.call_args_list], [self.target, self.old])
        self.assertEqual(json.loads(self.server.state_path.read_text())['current'], self.old)
        self.server.backup.assert_called_once_with(self.old)

    def test_auction_deploy_imports_catalogue_after_stop_before_start(self):
        self.server.auction = True
        events = []
        self.server.compose.side_effect = lambda *args: events.append(args[1:])
        self.server.start.side_effect = lambda target: events.append(('start',))
        self.server.activate(self.target, skip_backup=True, refresh_catalogue=True)
        self.assertEqual(events, [('stop', 'app'),
            ('run', '--rm', '--no-deps', '-T', 'setup', 'python', '-m',
             'gruk.database.auction_catalogue', '--current-event'), ('start',)])

    def test_rollback_does_not_require_new_catalogue_cli_in_old_image(self):
        self.server.auction = True
        self.server.activate(self.target, skip_backup=True)
        self.assertFalse(any('gruk.database.auction_catalogue' in call.args
                             for call in self.server.compose.call_args_list))

    def test_public_readiness_retries_transient_errors_but_is_bounded(self):
        response = Mock()
        response.__enter__ = Mock(return_value=Mock(status=200))
        response.__exit__ = Mock(return_value=False)
        unavailable = urllib.error.HTTPError('https://test.invalid', 503, 'reconnecting', {}, None)
        with patch.object(release.urllib.request, 'urlopen', side_effect=[unavailable, response]) as request, \
                patch.object(release.time, 'sleep'):
            release.wait_for_public('https://test.invalid')
            self.assertEqual(request.call_count, 2)
            self.assertEqual(request.call_args.args[0].get_header('User-agent'), release.RELEASE_USER_AGENT)
        with patch.object(release.urllib.request, 'urlopen', side_effect=urllib.error.URLError('offline')), \
                patch.object(release.time, 'monotonic', side_effect=[0, 61]):
            with self.assertRaisesRegex(RuntimeError, 'did not become ready'):
                release.wait_for_public('https://test.invalid')

    def test_public_behavior_checks_wait_for_tunnel_readiness(self):
        self.server.private = False
        self.server.host = 'test.invalid'
        self.server.container.side_effect = lambda service, **kw: service
        self.runner.side_effect = lambda *args, **kw: 'old-image' if args[2] == 'app' else 'true'
        events = []
        with patch.object(release, 'wait_for_public', side_effect=lambda url: events.append('ready')), \
                patch.object(release, 'smoke', side_effect=lambda *args, **kw: events.append('smoke')):
            self.server.activate(self.target)
        self.assertEqual(events, ['ready', 'smoke'])
        self.server.start.assert_called_once_with(self.target)

    def test_failed_migration_does_not_roll_code_back_across_schema_change(self):
        self.target['schema'] = 5
        self.server.schema.side_effect = [4, 5]
        self.server.start.side_effect = RuntimeError('new app failed')
        with self.assertRaises(RuntimeError):
            self.server.activate(self.target, migrate=True)
        self.server.start.assert_called_once_with(self.target)
        self.assertIsNotNone(json.loads(self.server.state_path.read_text())['pending'])

    def test_incompatible_rollback_stops_before_backup_or_service_changes(self):
        self.target['schema'] = 3
        with self.assertRaisesRegex(RuntimeError, 'Schema mismatch'):
            self.server.activate(self.target)
        self.server.backup.assert_not_called()
        self.server.compose.assert_not_called()

    def test_forward_migration_requires_explicit_flag(self):
        self.target['schema'] = 5
        with self.assertRaisesRegex(RuntimeError, '--migrate'):
            self.server.activate(self.target)
        self.server.compose.assert_not_called()

    def test_backup_failure_recovers_without_starting_candidate(self):
        self.server.backup.side_effect = RuntimeError('backup failed')
        with self.assertRaisesRegex(RuntimeError, 'backup failed'):
            self.server.activate(self.target)
        self.server.start.assert_called_once_with(self.old)

    def test_demo_release_skips_backup_but_stops_workers_and_applies_authorized_setup(self):
        self.target.update(schema=18, workers=['scheduler', 'renderer'])
        self.server.activate(self.target, migrate=True, skip_backup=True)
        self.server.backup.assert_not_called()
        self.assertEqual(self.server.compose.call_args_list[0].args, (self.old, 'stop', 'app'))
        self.server.compose.assert_any_call(self.target, 'run', '--rm', '--no-deps', '-T', 'setup')
        self.server.start.assert_called_once_with(self.target)
        self.server.check.assert_called_once_with(self.target)
        state = json.loads(self.server.state_path.read_text())
        self.assertEqual(state['current'], self.target)
        self.assertIsNone(state['backup'])
        self.assertIsNone(state['pending'])

    def test_demo_failed_health_still_recovers_compatible_image_without_backup(self):
        self.server.check.side_effect = RuntimeError('bad health')
        with self.assertRaisesRegex(RuntimeError, 'bad health'):
            self.server.activate(self.target, skip_backup=True)
        self.server.backup.assert_not_called()
        self.assertEqual([call.args[0] for call in self.server.start.call_args_list], [self.target, self.old])
        self.assertIsNone(json.loads(self.server.state_path.read_text())['pending'])

    def test_demo_failed_migration_keeps_changed_schema_closed_without_backup(self):
        self.target['schema'] = 18
        self.server.schema.side_effect = [4, 18]
        self.server.start.side_effect = RuntimeError('new app failed')
        with self.assertRaisesRegex(RuntimeError, 'new app failed'):
            self.server.activate(self.target, migrate=True, skip_backup=True)
        self.server.backup.assert_not_called()
        self.server.start.assert_called_once_with(self.target)
        self.server.compose.assert_any_call(self.target, 'stop', 'app')
        state = json.loads(self.server.state_path.read_text())
        self.assertEqual(state['pending'], {'target': 'new', 'backup': None})

    def test_demo_option_does_not_authorize_migration(self):
        self.target['schema'] = 18
        with self.assertRaisesRegex(RuntimeError, '--migrate'):
            self.server.activate(self.target, skip_backup=True)
        self.server.compose.assert_not_called()

    def test_demo_client_forwards_option_and_does_not_download_backups_even_on_failure(self):
        bundle = self.root / 'bundle'
        bundle.mkdir()
        for name in ('image.tar', 'compose.production.yaml', 'release-server.py'):
            (bundle / name).write_text('--skip-backup')
        release.write_json(bundle / 'release.json', dict(verified=True, smoke_checked=True,
            sha256={name: client.sha256(bundle / name) for name in
                    ('image.tar', 'compose.production.yaml', 'release-server.py')}))
        args = Namespace(action='deploy', bundle=str(bundle), host='demo.invalid', root='/opt/gruk',
                         migrate=True, skip_backup=True)
        for fail in (False, True):
            with self.subTest(fail=fail), patch.object(client, 'run') as run:
                def remote_result(*command, **kwargs):
                    if fail and command[-1].startswith('python3 '):
                        raise RuntimeError('activation failed')
                run.side_effect = remote_result
                if fail:
                    with self.assertRaisesRegex(RuntimeError, 'activation failed'):
                        client.remote(args)
                else:
                    client.remote(args)
                calls = [call.args for call in run.call_args_list]
                activation = next(call[-1] for call in calls if call[-1].startswith('python3 '))
                self.assertIn('--skip-backup', activation)
                self.assertIn('--migrate', activation)
                self.assertFalse(any('/backups' in str(arg) for call in calls for arg in call))

    def test_old_bundle_cannot_silently_ignore_demo_option(self):
        bundle = self.root / 'bundle'
        bundle.mkdir()
        (bundle / 'release-server.py').write_text('old helper')
        args = Namespace(action='deploy', bundle=str(bundle), host='demo.invalid', root='/opt/gruk',
                         migrate=True, skip_backup=True)
        with patch.object(client, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'predates --skip-backup'):
                client.remote(args)
        run.assert_not_called()

    def test_auction_workers_stop_before_backup_and_recover_with_web_image(self):
        self.old['workers'] = ['scheduler', 'renderer']
        self.target['workers'] = ['scheduler', 'renderer']
        self.server.container.side_effect = lambda service, **kw: service if service in ('app', 'scheduler', 'renderer') else None
        events = []
        self.server.compose.side_effect = lambda *args, **kw: events.append(args)
        self.server.backup.side_effect = lambda old: events.append(('backup',)) or 'verified.bak'
        self.server.check.side_effect = RuntimeError('bad health')
        with self.assertRaisesRegex(RuntimeError, 'bad health'):
            self.server.activate(self.target)
        self.assertEqual(events[:2], [(self.old, 'stop', 'app', 'scheduler', 'renderer'), ('backup',)])
        self.assertIn((self.target, 'stop', 'app', 'scheduler', 'renderer'), events)
        self.assertEqual([call.args[0] for call in self.server.start.call_args_list], [self.target, self.old])

    def test_worker_image_mismatch_refuses_release_before_backup(self):
        self.old['workers'] = ['scheduler']
        self.server.container.side_effect = lambda service, **kw: service
        self.runner.side_effect = ['old-image', 'unexpected-worker']
        with self.assertRaisesRegex(RuntimeError, 'auction worker differs'):
            self.server.activate(self.target)
        self.server.backup.assert_not_called()
        self.server.compose.assert_not_called()

    def test_enabling_auction_requires_authorized_setup_even_on_same_schema(self):
        self.target['workers'] = ['scheduler']
        with self.assertRaisesRegex(RuntimeError, 'explicit setup authorization'):
            self.server.activate(self.target)
        self.server.backup.assert_not_called()
        self.server.activate(self.target, migrate=True)
        self.server.compose.assert_any_call(self.target, 'run', '--rm', '--no-deps', '-T', 'setup')

    def test_bootstrap_records_actual_showcase_even_when_sql_is_requested(self):
        self.server.auction = True
        self.server.releases = self.root / 'releases'
        self.server.releases.mkdir()
        (self.root / 'compose.production.yaml').write_text('services:\n  app: {}\n')
        self.runner.side_effect = ['old-image', '4']
        state = release.Server.current(self.server)
        self.assertEqual(state['current']['workers'], [])
        self.assertEqual(state['current']['schema'], 4)

    def test_sql_deployment_rejects_showcase_only_verification_before_loading(self):
        self.server.private = False
        self.server.auction = True
        bundle = self.root / 'bundle'
        bundle.mkdir()
        release.write_json(bundle / 'release.json', dict(verified=True, smoke_checked=True,
            commit='a' * 40, checked_backend='showcase'))
        with self.assertRaisesRegex(ValueError, 'verified with --auction'):
            self.server.candidate(bundle)
        self.runner.assert_not_called()

    def test_recorded_backend_overrides_new_environment_during_rollback(self):
        self.server.releases = self.root / 'releases'
        folder = self.server.releases / 'old'
        folder.mkdir(parents=True)
        compose = folder / 'compose.production.yaml'
        compose.write_text('services:\n  app: {}\n')
        self.server.env_file = self.root / '.env.production'
        self.server.environment = {'AUCTION_BACKEND': 'sql'}
        self.server.project = 'gruk-demo'
        release.Server.compose(self.server, dict(id='old', image='old-image', workers=[],
            compose_sha256=release.digest(compose)), 'config', '--quiet')
        override = json.loads((folder / 'image.json').read_text())
        self.assertEqual(override['services']['app']['environment']['AUCTION_BACKEND'], 'showcase')

    def test_only_one_release_can_hold_the_lock(self):
        with release.release_lock(self.root):
            with self.assertRaises(FileExistsError):
                with release.release_lock(self.root):
                    self.fail('Concurrent deployment acquired lock')
        self.assertFalse((self.root / 'release.lock').exists())

    def test_changed_compose_file_is_rejected(self):
        self.server.releases = self.root / 'releases'
        folder = self.server.releases / 'new'
        folder.mkdir(parents=True)
        (folder / 'compose.production.yaml').write_text('changed')
        with self.assertRaisesRegex(RuntimeError, 'Compose file has changed'):
            release.Server.compose(self.server, dict(id='new', compose_sha256='wrong'), 'up')

    def test_failed_child_smoke_is_reported_as_release_failure(self):
        self.server.host = 'localhost'
        self.runner.side_effect = subprocess.CalledProcessError(1, ['docker', 'exec'], stderr='missing asset')
        with self.assertRaisesRegex(RuntimeError, 'Smoke check failed'):
            release.Server.check(self.server)

    def test_changed_bundle_is_rejected_before_loading_image(self):
        bundle = self.root / 'bundle'
        bundle.mkdir()
        (bundle / 'image.tar').write_text('changed bytes')
        release.write_json(bundle / 'release.json', dict(verified=True, commit='a' * 40,
            image='sha256:' + 'b' * 64, schema=4, sha256={'image.tar': 'wrong'}))
        with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
            release.Server.candidate(self.server, bundle)
        self.runner.assert_not_called()

    def test_legacy_release_smoke_does_not_require_new_room_assets(self):
        agents = []
        class LegacyHandler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                agents.append(self.headers.get('User-Agent'))
                status = 404 if self.path.startswith('/static/') else 200
                if self.path == '/auction' and 'accepted=1' not in self.headers.get('Cookie', ''):
                    status = 302
                self.send_response(status)
                self.end_headers()
                self.wfile.write(b'<dialog id="auction-name-dialog" data-csrf="test-token"></dialog>')

            def do_POST(self):
                agents.append(self.headers.get('User-Agent'))
                self.rfile.read(int(self.headers.get('Content-Length', 0)))
                self.send_response(200 if self.headers.get('X-CSRF-Token') == 'test-token' else 403)
                self.send_header('Set-Cookie', 'accepted=1')
                self.end_headers()
        server = ThreadingHTTPServer(('127.0.0.1', 0), LegacyHandler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f'http://127.0.0.1:{server.server_port}'
            release.smoke(url, room=False)
            with self.assertRaisesRegex(RuntimeError, '404'):
                release.smoke(url, room=True)
            self.assertTrue(agents)
            self.assertEqual(set(agents), {release.RELEASE_USER_AGENT})
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
