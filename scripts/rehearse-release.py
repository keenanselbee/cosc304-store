"""Rehearse deployment, failed health recovery and rollback on an isolated local stack."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
from uuid import uuid4

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('--smoke-only', action='store_true', help='Check startup/HTTP without failure and restore drills')
    parser.add_argument('--auction', action='store_true', help='Include the SQL auction and restricted scheduler')
    args = parser.parse_args()
    manifest = json.loads((args.bundle / 'release.json').read_text())
    manifest.pop('rehearsed', None)
    manifest.pop('smoke_checked', None)
    manifest.pop('checked_backend', None)
    # A failed repeat must not retain the successful result from an earlier run.
    (args.bundle / 'release.json').write_text(json.dumps(manifest, indent=2) + '\n')
    control = args.bundle / 'release-server.py'
    with control.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != manifest['sha256']['release-server.py']:
            raise ValueError('Release control script changed after verification')
    # Exercise the control script that will actually be uploaded, not a newer working copy.
    spec = importlib.util.spec_from_file_location('release_server', control)
    release = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(release)
    project = 'gruk-rehearsal-' + uuid4().hex[:12]
    root = Path('tmp') / project
    root.mkdir(parents=True)
    root = root.resolve()
    shutil.copy2(args.bundle / 'compose.production.yaml', root / 'compose.production.yaml')
    settings = dict(PUBLIC_HOST='localhost', TUNNEL_TOKEN='', AUCTION_BACKEND='sql' if args.auction else 'showcase', **{
        key: 'Rehearse!' + secrets.token_urlsafe(30)
        for key in ('DB_ADMIN_PASSWORD', 'DB_APP_PASSWORD', 'DB_SCHEDULER_PASSWORD', 'DB_RENDERER_PASSWORD', 'GRUK_PASSWORD', 'FLASK_SECRET_KEY')})
    environment = {key: value for key, value in os.environ.items() if key not in settings}
    env_file = root / '.env.production'
    env_file.write_text(''.join(f'{key}={value}\n' for key, value in settings.items()))
    env_file.chmod(0o600)
    override = root / 'image.json'
    workers = ['scheduler', 'renderer'] if args.auction else []
    release.write_json(override, {'services': {name: {'image': manifest['image']} for name in ('app', 'setup', *workers)}})
    compose = ['docker', 'compose', '-p', project, *(['--profile', 'auction'] if args.auction else []), '--env-file', str(env_file),
               '-f', str(root / 'compose.production.yaml'), '-f', str(override)]
    bad_tag = project + ':broken'
    base_tag = project + ':base'
    try:
        release.run(*compose, 'up', '-d', '--wait', '--wait-timeout', '180', 'sqlserver', env=environment)
        release.run(*compose, 'run', '--rm', '--no-deps', '-T', 'setup', env=environment)
        release.run(*compose, 'up', '-d', '--no-deps', '--no-build', '--wait', '--wait-timeout', '120', *workers, 'app', env=environment)
        server = release.Server(root, project, private=True)
        if args.smoke_only:
            # Exercise the ordinary demo release path, including stopping and
            # restarting the workers, without backup/restore drills.
            with release.release_lock(root):
                target = server.candidate(args.bundle)
                server.activate(target, skip_backup=True, refresh_catalogue=True)
                assert server.current()['backup'] is None
                assert not (root / 'backups').exists()
        else:
            with release.release_lock(root):
                before = server.current()['current']
                recovery = None
                if args.auction:
                    # Reuse the working-image drill's SQL fixture and digest
                    # checks against the exact source packaged in this bundle.
                    fixture_path = args.bundle / 'source/scripts/rehearse-auction-recovery.py'
                    spec = importlib.util.spec_from_file_location('auction_recovery', fixture_path)
                    recovery = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(recovery)
                    server.stop(before)
                    fixture = json.loads(server.sql(before, recovery.FIXTURE, True))
                    assert fixture['jobs'] == {'pending': 1, 'working': 1}
                    snapshot = json.loads(server.sql(before, recovery.snapshot(), True))
                first = server.candidate(args.bundle)
                server.activate(first)
                first_backup = server.current()['backup']
                server.check()
                if recovery:
                    import time
                    until = time.monotonic() + 60
                    while True:
                        jobs = json.loads(server.sql(first,
                            "import json\nwith get_connection() as c:\n print(json.dumps(dict(c.execute('SELECT status,COUNT(*) FROM auction_deed_render GROUP BY status'))))\n", True))
                        if jobs == {'ready': 2}:
                            break
                        if time.monotonic() >= until:
                            raise AssertionError('Saved deed jobs did not recover')
                        time.sleep(2)
                # Real running-image failure: login health is OK, but a required room asset is missing.
                release.run('docker', 'tag', manifest['image'], base_tag)
                release.run('docker', 'build', '-t', bad_tag, '-', input=
                            f'FROM {base_tag}\nRUN rm /app/static/css/auction-room.css\n')
                broken = server.candidate(args.bundle)
                broken['image'] = release.run('docker', 'image', 'inspect', bad_tag, '--format', '{{.Id}}', capture=True)
                release.write_json(server.releases / broken['id'] / 'release.json', broken)
                try:
                    server.activate(broken)
                    raise AssertionError('Broken release unexpectedly passed')
                except RuntimeError as error:
                    if 'Smoke check failed' not in str(error):
                        raise
                assert server.current()['current'] == first
                server.check()
                server.activate(before)
                server.check()
                assert server.current()['current'] == before
                if recovery:
                    server.stop(before)
                    after = json.loads(server.sql(before, recovery.snapshot(), True))
                    for table in ('customer', 'ordersummary', 'orderproduct', 'auction_participant',
                                  'auction_bid', 'auction_award', 'auction_round',
                                  'auction_request_receipt', 'auction_host_operation'):
                        assert snapshot[table] == after[table], 'Recovery changed durable data: ' + table
                # Verify a real backup can be restored to a separate database, not just checksummed.
                backup = first_backup
                restore = 'test_restore_' + uuid4().hex
                server.sql(before,
                    f"with get_connection('master', autocommit=True) as c:\n"
                    f" rows=list(c.execute(\"RESTORE FILELISTONLY FROM DISK='/var/opt/mssql/{backup}'\"))\n"
                    " moves=[]\n"
                    f" for n,row in enumerate(rows):\n  moves.append(\"MOVE N'\"+row[0].replace(\"'\",\"''\")+\"' TO N'/var/opt/mssql/data/{restore}_\"+str(n)+\".dat'\")\n"
                    f" cur=c.execute(\"RESTORE DATABASE [{restore}] FROM DISK='/var/opt/mssql/{backup}' WITH \"+', '.join(moves))\n"
                    " while cur.nextset(): pass\n"
                    f" assert c.execute('SELECT COUNT(*) FROM [{restore}].dbo.product').fetchone()[0] == c.execute('SELECT COUNT(*) FROM orders.dbo.product').fetchone()[0]\n")
                if recovery:
                    restored = json.loads(server.sql(before, recovery.snapshot(restore), True))
                    assert snapshot == restored, 'Restored backup differs from the stopped-writer snapshot'
                server.sql(before, f"with get_connection('master', autocommit=True) as c:\n c.execute('DROP DATABASE [{restore}]')\n")
    finally:
        # The unique project owns only disposable containers and volumes. Production is never selected.
        if not project.startswith('gruk-rehearsal-'):
            raise RuntimeError('Refusing cleanup outside rehearsal project')
        cleanup = subprocess.run([*compose, 'down', '-v', '--remove-orphans'], check=False, env=environment)
        if cleanup.returncode:
            raise RuntimeError(f'Rehearsal cleanup failed; inspect {root} before retrying')
        subprocess.run(['docker', 'image', 'rm', bad_tag, base_tag], check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        env_file.unlink(missing_ok=True)
    manifest['smoke_checked'] = True
    manifest['checked_backend'] = 'sql' if args.auction else 'showcase'
    if not args.smoke_only:
        manifest['rehearsed'] = True
    release.write_json(args.bundle / 'release.json', manifest)
    print('PASS: production startup and HTTP.' if args.smoke_only else
          'PASS: deployment, real smoke failure recovery, explicit rollback and disposable backup restore.')


if __name__ == '__main__':
    main()
