"""Install a verified image on the existing Compose server; never restore SQL automatically."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
from http.cookies import SimpleCookie
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from uuid import uuid4

RELEASE_USER_AGENT = 'Gruk-Release-Check/1.0'

# Approved shop selection, separate from the ten auction lots. Keep historical
# products retired; a schema upgrade alone does not apply this content import.
SHOP_PRODUCTS = {
    'Weapons': {1, 2}, 'Armour': {3, 4, 5, 13, 15}, 'Potions': {6, 7, 8, 22},
    'Adventuring Gear': {14, 25}, 'Magic & Curios': {18, 24},
}


def check_shop_catalogue(request):
    """Read-only check of the complete shop and each category's rendered cards."""
    selections = [('', set().union(*SHOP_PRODUCTS.values())), *SHOP_PRODUCTS.items()]
    for category, expected in selections:
        path = '/listprod' + ('?' + urllib.parse.urlencode({'category': category}) if category else '')
        html = request(path).decode()
        actual = {int(value) for value in re.findall(r'href="/product\?id=(\d+)"', html)}
        if actual != expected:
            raise RuntimeError(f'Shop catalogue mismatch for {category or "All"}: '
                               f'expected {sorted(expected)}, got {sorted(actual)}. '
                               'Validate/apply the shop catalogue content import; do not reset the database.')


def run(*args, capture=False, **kwargs):
    result = subprocess.run(args, text=True, stdout=subprocess.PIPE, check=True, **kwargs)
    if capture:
        return result.stdout.strip()
    if result.stdout:
        print(result.stdout, file=sys.stderr, end='')


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, value):
    temporary = path.with_suffix('.new')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    os.replace(temporary, path)


@contextmanager
def release_lock(root):
    path = root / 'release.lock'
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.write(descriptor, str(os.getpid()).encode())
    os.close(descriptor)
    try:
        yield
    finally:
        path.unlink()


def smoke(url, internal_host=None, room=True):
    """Check HTTP/CSRF and entry guards without creating accounts or purchases."""
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None
    opener = urllib.request.build_opener(NoRedirect())
    cookies = SimpleCookie()

    def request(path, expected=200, payload=None, token=None):
        headers = {'User-Agent': RELEASE_USER_AGENT,
                   'Cookie': '; '.join(f'{key}={value.value}' for key, value in cookies.items())}
        if internal_host:
            headers.update(Host=internal_host, **{'CF-Connecting-IP': '127.0.0.1', 'X-Forwarded-Proto': 'https'})
        if token:
            headers['X-CSRF-Token'] = token
        if payload is not None:
            headers['Content-Type'] = 'application/json'
        req = urllib.request.Request(url + path, headers=headers,
                                     data=json.dumps(payload).encode() if payload is not None else None)
        try:
            response = opener.open(req, timeout=30)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            if response.status != expected:
                raise RuntimeError(f'Smoke check failed: {path} returned {response.status}, expected {expected}')
            for header in response.headers.get_all('Set-Cookie', []):
                cookies.load(header)
            return response.read()

    request('/auction', 302)
    shop = request('/').decode()
    token = re.search(r'id="auction-name-dialog"[^>]*data-csrf="([^"]+)"', shop)
    if not token:
        raise RuntimeError('Shop did not expose the guest-entry form')
    account_entry = 'id="auction-password"' in shop
    # Shop visits reset unfinished dialogue. Finish browsing before entry.
    if account_entry:
        check_shop_catalogue(request)
    request('/auction/entry', 403, {'action': 'start'})
    for choice in ({'action': 'start'}, {'action': 'elf', 'answer': 'no'},
                   {'action': 'count', 'answer': 'dozens'}):
        request('/auction/entry', payload=choice, token=token[1])
    request('/auction/entry', 422 if account_entry else 200,
            {'action': 'name', 'name': 'Release Check'}, token[1])
    room_html = request('/auction', 302 if account_entry else 200).decode()
    if account_entry:
        request('/register')
    request('/login')
    assets = ('images/auction/backgrounds/auction-room.png',
                  'css/auction-room.css', 'js/auction-room.js')
    for asset in assets if room else ():
        request('/static/' + asset)
    if room and not account_entry:
        # Follow the selected artwork, including when checking an older release.
        for kind in ('lanterns', 'fire'):
            paths = set(re.findall(rf'src="(/static/images/auction/{kind}/[^\"]+)"', room_html))
            if not paths:
                raise RuntimeError(f'Room did not include its {kind} artwork')
            for path in paths:
                request(path)


def wait_for_public(url, timeout=60):
    """Allow the existing tunnel to reconnect before checking application behavior."""
    deadline = time.monotonic() + timeout
    while True:
        try:
            request = urllib.request.Request(url + '/login', headers={'User-Agent': RELEASE_USER_AGENT})
            with urllib.request.urlopen(request, timeout=5) as response:
                if response.status == 200:
                    return
        except urllib.error.HTTPError as error:
            if error.code < 500:
                raise
        except (urllib.error.URLError, TimeoutError):
            pass
        if time.monotonic() >= deadline:
            raise RuntimeError('Public tunnel did not become ready within the timeout')
        time.sleep(2)


class Server:
    def __init__(self, root, project='gruk-demo', private=False):
        self.root = Path(root).resolve()
        self.project = project
        self.private = private
        self.env_file = self.root / '.env.production'
        if not self.env_file.is_file():
            raise ValueError('Bootstrap the server and its private .env.production first')
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]+', project):
            raise ValueError('Invalid Compose project name')
        settings = dict(re.findall(r'^([A-Z_]+)=(.*)$', self.env_file.read_text(), re.M))
        self.auction = settings.get('AUCTION_BACKEND', 'showcase').strip().strip('"\'') == 'sql'
        self.host = settings.get('PUBLIC_HOST', '').strip().strip('"\'')
        if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9.-]*', self.host):
            raise ValueError('PUBLIC_HOST must be a hostname')
        if private and (not project.startswith('gruk-rehearsal-') or self.host != 'localhost'):
            raise ValueError('Private rehearsal is restricted to gruk-rehearsal-* with localhost')
        if os.name != 'nt' and self.env_file.stat().st_mode & 0o077:
            raise ValueError('Set .env.production permissions to 600')
        self.environment = {key: value for key, value in os.environ.items() if key not in settings}
        self.releases = self.root / 'releases'
        self.releases.mkdir(exist_ok=True)
        self.state_path = self.root / 'release-state.json'

    def container(self, service, required=True):
        ids = run('docker', 'ps', '-aq', '--filter', f'label=com.docker.compose.project={self.project}',
                  '--filter', f'label=com.docker.compose.service={service}',
                  '--filter', 'label=com.docker.compose.oneoff=False', capture=True).split()
        if len(ids) != 1:
            if not required and not ids:
                return None
            raise RuntimeError(f'Expected one existing {service} container; bootstrap/inspect the stack first')
        return ids[0]

    def compose(self, release, *args, **kwargs):
        directory = self.releases / release['id']
        if digest(directory / 'compose.production.yaml') != release['compose_sha256']:
            raise RuntimeError('Recorded Compose file has changed')
        write_json(directory / 'image.json', {'services': {
            name: {'image': release['image'], 'environment': {
                'AUCTION_BACKEND': 'sql' if release.get('workers') else 'showcase'}}
            for name in ('app', 'setup', *release.get('workers', []))}})
        return run('docker', 'compose', '-p', self.project, '--env-file', str(self.env_file),
                   '-f', str(directory / 'compose.production.yaml'), '-f', str(directory / 'image.json'),
                   *args, env=self.environment, **kwargs)

    def sql(self, release, code, capture=False):
        # Both old flat releases and the new package use the same private connection API.
        imports = ('try:\n from gruk.database.connection import get_connection\n'
                   'except ModuleNotFoundError:\n from db import get_connection\n')
        return self.compose(release, 'run', '--rm', '--no-deps', '-T', 'setup',
                            'python', '-', input=imports + code, capture=capture)

    def schema(self, release):
        return int(self.sql(release, "with get_connection() as c:\n print(c.execute('SELECT MAX(version) FROM schema_version').fetchone()[0])\n", True))

    def current(self):
        if self.state_path.exists():
            state = json.loads(self.state_path.read_text())
            if state.get('pending'):
                raise RuntimeError('An interrupted release needs inspection; see release-state.json before proceeding')
            return state
        # First managed release: retain the actually running image and its existing Compose file.
        image = run('docker', 'inspect', self.container('app'), '--format', '{{.Image}}', capture=True)
        version = int(run('docker', 'run', '--rm', '--entrypoint', 'python', image, '-c',
                          'try:\n from gruk.database.setup import VERSION\nexcept ModuleNotFoundError:\n from database_setup import VERSION\nprint(VERSION)', capture=True))
        name = 'bootstrap-' + uuid4().hex[:12]
        directory = self.releases / name
        directory.mkdir()
        shutil.copy2(self.root / 'compose.production.yaml', directory / 'compose.production.yaml')
        # Capture the services that actually exist, not the mode requested for
        # the next release. The live schema-4 showcase has no auction workers.
        workers = [name for name in ('scheduler', 'renderer') if self.container(name, required=False)]
        release = dict(id=name, image=image, schema=version, workers=workers,
                       compose_sha256=digest(directory / 'compose.production.yaml'))
        write_json(directory / 'release.json', release)
        state = dict(current=release, previous=None, pending=None)
        write_json(self.state_path, state)
        return state

    def candidate(self, bundle):
        bundle = Path(bundle).resolve()
        manifest = json.loads((bundle / 'release.json').read_text())
        if not manifest.get('verified') or not re.fullmatch(r'[a-f0-9]{40}', manifest['commit']):
            raise ValueError('Expected a verified commit bundle')
        if not self.private and not manifest.get('smoke_checked'):
            raise ValueError('Bundle must pass production startup/HTTP checks')
        if self.auction and not self.private and manifest.get('checked_backend') != 'sql':
            raise ValueError('SQL auction deployment requires a bundle verified with --auction')
        if not re.fullmatch(r'sha256:[a-f0-9]{64}', manifest['image']) or type(manifest['schema']) is not int:
            raise ValueError('Invalid image or schema in bundle')
        for name in ('image.tar', 'compose.production.yaml', 'release-server.py'):
            if digest(bundle / name) != manifest['sha256'][name]:
                raise ValueError('Bundle checksum mismatch: ' + name)
        if shutil.disk_usage(self.root).free < (bundle / 'image.tar').stat().st_size + 512 * 1024**2:
            raise RuntimeError('Insufficient free space for image loading and backup; free space before deploying')
        run('docker', 'load', '-i', str(bundle / 'image.tar'))
        actual = run('docker', 'image', 'inspect', manifest['image'], '--format', '{{.Id}}', capture=True)
        if actual != manifest['image']:
            raise ValueError('Loaded image differs from verified image')
        version = int(run('docker', 'run', '--rm', '--entrypoint', 'python', actual, '-c',
                          'from gruk.database.setup import VERSION; print(VERSION)', capture=True))
        if version != manifest['schema']:
            raise ValueError('Image schema differs from manifest')
        name = manifest['commit'] + '-' + uuid4().hex[:8]
        directory = self.releases / name
        directory.mkdir()
        shutil.copy2(bundle / 'compose.production.yaml', directory / 'compose.production.yaml')
        workers = self.workers(directory / 'compose.production.yaml')
        release = dict(id=name, image=actual, schema=version, commit=manifest['commit'], workers=workers,
                       compose_sha256=digest(directory / 'compose.production.yaml'))
        write_json(directory / 'release.json', release)
        self.compose(release, 'config', '--quiet')
        return release

    def backup(self, release):
        name = 'gruk-' + datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-') + uuid4().hex[:8] + '.bak'
        sql_path = '/var/opt/mssql/' + name
        self.sql(release, f"with get_connection('master', autocommit=True) as c:\n"
                 f" for query in [\"BACKUP DATABASE [orders] TO DISK='{sql_path}' WITH COPY_ONLY,INIT,CHECKSUM\","
                 f"\"RESTORE VERIFYONLY FROM DISK='{sql_path}' WITH CHECKSUM\"]:\n"
                 "  cursor=c.execute(query)\n  while cursor.nextset(): pass\n")
        target = self.root / 'backups'
        target.mkdir(exist_ok=True)
        run('docker', 'cp', self.container('sqlserver') + ':' + sql_path, str(target / name))
        (target / (name + '.sha256')).write_text(digest(target / name) + '  ' + name + '\n')
        return name

    def workers(self, compose_file):
        if not self.auction:
            return []
        if not re.search(r'^  scheduler:\s*$', compose_file.read_text(), re.M):
            raise ValueError('SQL auction releases require a supervised scheduler service')
        workers = ['scheduler']
        if re.search(r'^  renderer:\s*$', compose_file.read_text(), re.M):
            workers.append('renderer')
        return workers  # Older releases remain recoverable with their original worker set.

    def stop(self, release):
        # Stop every writer before backup, migration or restoring a previous image.
        self.compose(release, 'stop', 'app', *release.get('workers', []))

    def start(self, release):
        self.compose(release, 'up', '-d', '--no-deps', '--no-build', '--pull', 'never',
                     '--wait', '--wait-timeout', '120', *release.get('workers', []), 'app')

    def check(self, target=None):
        # Exercise the running Gunicorn server, including real SQL reads and guest entry.
        source = Path(__file__).read_text()
        # The first captured live release may predate the atmospheric room.
        room = not (target and target['id'].startswith('bootstrap-'))
        try:
            run('docker', 'exec', '-i', '-e', 'GRUK_SMOKE_ONLY=1', self.container('app'), 'python', '-',
                input=source + f"\nsmoke('http://127.0.0.1:5000', {self.host!r}, room={room!r})\n", stderr=subprocess.PIPE)
        except subprocess.CalledProcessError as error:
            print(error.stderr, file=sys.stderr)
            raise RuntimeError('Smoke check failed in the running image') from error

    def activate(self, target, migrate=False, *, skip_backup=False, refresh_catalogue=False):
        state = self.current()
        old = state['current']
        actual = run('docker', 'inspect', self.container('app'), '--format', '{{.Image}}', capture=True)
        if actual != old['image']:
            raise RuntimeError('Running image differs from recorded release; inspect before deploying')
        for worker in old.get('workers', []):
            if run('docker', 'inspect', self.container(worker), '--format', '{{.Image}}', capture=True) != old['image']:
                raise RuntimeError('Running auction worker differs from recorded release; inspect before deploying')
        schema = self.schema(old)
        if schema != old['schema']:
            raise RuntimeError('Database schema differs from recorded release; inspect before deploying')
        if schema > target['schema'] or (schema < target['schema'] and not migrate):
            raise RuntimeError('Schema mismatch: forward upgrades require --migrate; rollback never restores SQL')
        workers_changed = old.get('workers', []) != target.get('workers', [])
        if workers_changed and not migrate:
            raise RuntimeError('Auction service/grant changes require --migrate and explicit setup authorization')
        tunnel = self.container('tunnel', required=not self.private)
        tunnel_running = bool(tunnel and run('docker', 'inspect', tunnel, '--format', '{{.State.Running}}', capture=True) == 'true')
        if not self.private and not tunnel_running:
            raise RuntimeError('Expected the existing public tunnel to be running')
        state['pending'] = dict(target=target['id'], backup=None)
        write_json(self.state_path, state)
        try:
            if tunnel_running:
                run('docker', 'stop', tunnel)
            self.stop(old)
            if not skip_backup:
                state['pending']['backup'] = self.backup(old)
            state['backup'] = state['pending']['backup']
            write_json(self.state_path, state)
            if schema < target['schema'] or workers_changed:
                self.compose(target, 'run', '--rm', '--no-deps', '-T', 'setup')
            if self.auction and refresh_catalogue:
                # Catalogue content is deployed with its artwork, outside schema
                # migrations. Saved rounds/awards and existing lineup flags survive.
                self.compose(target, 'run', '--rm', '--no-deps', '-T', 'setup',
                             'python', '-m', 'gruk.database.auction_catalogue', '--current-event')
            self.start(target)
            self.check(target)
            if tunnel_running:
                run('docker', 'start', tunnel)
                wait_for_public('https://' + self.host)
                smoke('https://' + self.host, room=not target['id'].startswith('bootstrap-'))
            write_json(self.state_path, dict(current=target, previous=old, pending=None,
                                             backup=state['pending']['backup']))
        except BaseException:
            if tunnel_running:
                run('docker', 'stop', tunnel)
            self.stop(target)
            # Refuse code rollback across a committed schema change. Never restore user data.
            if self.schema(old) == old['schema']:
                self.start(old)
                # Old pre-room releases may not have the new assets; readiness still applies.
                if tunnel_running:
                    run('docker', 'start', tunnel)
                    wait_for_public('https://' + self.host)
                state['pending'] = None
                write_json(self.state_path, state)
                print('Previous image restored; database was not restored.', file=sys.stderr)
            else:
                print('Schema changed: access remains stopped. Inspect the pending release; '
                      'no database is restored automatically.', file=sys.stderr)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('deploy', 'status', 'rollback'))
    parser.add_argument('--root', default='/opt/gruk')
    parser.add_argument('--bundle')
    parser.add_argument('--to')
    parser.add_argument('--migrate', action='store_true')
    parser.add_argument('--skip-backup', action='store_true',
                        help='Disposable demo data: skip SQL backup; does not reset data')
    parser.add_argument('--project', default='gruk-demo')
    parser.add_argument('--private', action='store_true', help='Disposable local rehearsal only')
    args = parser.parse_args()
    server = Server(args.root, args.project, args.private)
    if args.action == 'status':
        print(server.state_path.read_text() if server.state_path.exists() else 'No managed release yet.')
        print(run('docker', 'inspect', server.container('app'), '--format',
                  '{{.Image}} {{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}', capture=True))
        return
    with release_lock(server.root):
        if args.action == 'deploy':
            if not args.bundle:
                parser.error('deploy requires --bundle')
            server.activate(server.candidate(args.bundle), args.migrate, skip_backup=args.skip_backup,
                            refresh_catalogue=True)
        else:
            if not args.to or not re.fullmatch(r'(?:bootstrap-[a-f0-9]{12}|[a-f0-9]{40}-[a-f0-9]{8})', args.to):
                parser.error('rollback requires a recorded release ID')
            target = json.loads((server.releases / args.to / 'release.json').read_text())
            server.activate(target, skip_backup=args.skip_backup)
    print(server.state_path.read_text())


if __name__ == '__main__' and not os.getenv('GRUK_SMOKE_ONLY'):
    main()
