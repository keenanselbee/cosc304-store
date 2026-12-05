"""Build/test an exact Git commit, then explicitly deploy that verified bundle over SSH."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import tarfile
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def run(*args, capture=False, **kwargs):
    result = subprocess.run(args, check=True, text=True,
                            stdout=subprocess.PIPE if capture else None, **kwargs)
    return result.stdout.strip() if capture else None


def sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify(revision, check_only=False, *, auction=False, recovery=False):
    if check_only and recovery:
        raise ValueError('--recovery requires an exported release bundle')
    commit = run('git', 'rev-parse', '--verify', revision + '^{commit}', capture=True, cwd=ROOT)
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Expected a full Git commit')
    output = ROOT / 'tmp/releases' / commit
    if output.exists():
        raise ValueError(f'Release directory already exists: {output}. Move it aside before rebuilding.')
    output.mkdir(parents=True)
    source = output / 'source'
    source.mkdir()
    archive = output / 'source.tar'
    run('git', 'archive', '--format=tar', '-o', str(archive), commit, cwd=ROOT)
    with tarfile.open(archive) as bundle:
        bundle.extractall(source, filter='data')
    image = 'gruk-release:' + commit
    print(f'Building committed source {commit}; uncommitted files are not included.', flush=True)
    run('docker', 'build', '--platform', 'linux/amd64', '-t', image, str(source))
    image_id = run('docker', 'image', 'inspect', image, '--format', '{{.Id}}', capture=True)
    # Use the SQL image pinned in the exact committed production configuration.
    config = (source / 'compose.production.yaml').read_text()
    sql_image = re.search(r'image: (mcr\.microsoft\.com/mssql/server:[^\s]+)', config).group(1)
    name = 'gruk-check-' + uuid4().hex[:12]
    sql_name = name + '-sql'
    password = 'Test!' + secrets.token_urlsafe(28)
    env = dict(os.environ, MSSQL_SA_PASSWORD=password, DB_PASSWORD=password,
               GRUK_PASSWORD='Test!' + secrets.token_urlsafe(24))
    try:
        run('docker', 'network', 'create', name)
        run('docker', 'run', '-d', '--name', sql_name, '--network', name, '--platform', 'linux/amd64',
            '-e', 'ACCEPT_EULA=Y', '-e', 'MSSQL_PID=Developer', '-e', 'MSSQL_SA_PASSWORD', sql_image, env=env)
        run('docker', 'run', '--rm', '--network', name, '--platform', 'linux/amd64',
            '-e', 'APP_ENV=development', '-e', 'DB_HOST=' + sql_name, '-e', 'DB_USER=sa',
            '-e', 'DB_NAME=test_release_' + uuid4().hex, '-e', 'DB_PASSWORD', '-e', 'GRUK_PASSWORD',
            '--mount', f'type=bind,source={source},target=/checks,readonly',
            '--entrypoint', 'python', image_id, '/checks/scripts/check-release.py', env=env)
    finally:
        # Names are unique to this invocation; never touch the development/production stack.
        subprocess.run(['docker', 'rm', '-f', '-v', sql_name], stdout=subprocess.DEVNULL, check=False)
        subprocess.run(['docker', 'network', 'rm', name], stdout=subprocess.DEVNULL, check=False)
    schema = int(run('docker', 'run', '--rm', '--entrypoint', 'python', image_id, '-c',
                     'from gruk.database.setup import VERSION; print(VERSION)', capture=True))
    run('docker', 'run', '--rm', '--entrypoint', 'gunicorn', image_id, '--check-config', 'app:app')
    if check_only:
        print('Image checks passed. No release archive or deployment rehearsal requested.')
        return
    run('docker', 'save', '-o', str(output / 'image.tar'), image_id)
    shutil.copy2(source / 'compose.production.yaml', output / 'compose.production.yaml')
    shutil.copy2(source / 'scripts/release-server.py', output / 'release-server.py')
    manifest = dict(commit=commit, image=image_id, schema=schema, verified=True,
                    sha256={name: sha256(output / name) for name in
                            ('image.tar', 'compose.production.yaml', 'release-server.py')})
    (output / 'release.json').write_text(json.dumps(manifest, indent=2) + '\n')
    rehearsal = [sys.executable, str(source / 'scripts/rehearse-release.py'), str(output)]
    if auction:
        rehearsal.append('--auction')
    if not recovery:
        rehearsal.append('--smoke-only')
    run(*rehearsal, cwd=ROOT)
    print(f'Verified release: {output}\nDeploy this bundle; do not rebuild it on the server.')


def remote(args):
    if not re.fullmatch(r'(?:[a-zA-Z0-9_-]+@)?[a-zA-Z0-9][a-zA-Z0-9.-]*', args.host):
        raise ValueError('Use an SSH host or user@host; configure ports/keys in your SSH config')
    if not re.fullmatch(r'/[a-zA-Z0-9_/-]+', args.root) or '..' in Path(args.root).parts:
        raise ValueError('Use an absolute server directory without spaces or traversal')
    ssh = ['ssh', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', args.host]
    scp = ['scp', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes']
    bundle = Path(args.bundle).resolve() if args.action == 'deploy' else None
    script = bundle / 'release-server.py' if bundle else ROOT / 'scripts/release-server.py'
    if getattr(args, 'skip_backup', False) and '--skip-backup' not in script.read_text():
        raise ValueError('This bundle predates --skip-backup; prepare and check an updated release helper first')
    upload = '/tmp/gruk-release-' + uuid4().hex
    run(*ssh, 'umask 077 && mkdir ' + shlex.quote(upload))
    if bundle:
        manifest = json.loads((bundle / 'release.json').read_text())
        if not manifest.get('verified') or not manifest.get('smoke_checked'):
            raise ValueError('Bundle must pass image tests and production startup/HTTP checks')
        for name in ('image.tar', 'compose.production.yaml', 'release-server.py'):
            if sha256(bundle / name) != manifest['sha256'][name]:
                raise ValueError('Bundle changed after verification: ' + name)
        for name in (*manifest['sha256'], 'release.json'):
            run(*scp, str(bundle / name), args.host + ':' + upload + '/')
    else:
        run(*scp, str(script), args.host + ':' + upload + '/release-server.py')
    command = ['python3', upload + '/release-server.py', args.action, '--root', args.root]
    if bundle:
        command += ['--bundle', upload]
    if args.action == 'deploy' and args.migrate:
        command += ['--migrate']
    if getattr(args, 'skip_backup', False):
        command += ['--skip-backup']
    if args.action == 'rollback':
        command += ['--to', args.to]
    try:
        run(*ssh, shlex.join(command))
    finally:
        # Copy verified SQL backups off the server even if activation failed.
        if args.action in ('deploy', 'rollback') and not args.skip_backup:
            destination = ROOT / 'tmp/release-backups'
            destination.mkdir(parents=True, exist_ok=True)
            run(*scp, '-r', args.host + ':' + shlex.quote(args.root.rstrip('/') + '/backups'), str(destination))
            for checksum in (destination / 'backups').glob('*.sha256'):
                if sha256(checksum.with_suffix('')) != checksum.read_text().split()[0]:
                    raise RuntimeError('Downloaded backup checksum mismatch: ' + checksum.name)
            print(f'Off-server backups verified in {destination / "backups"}')
    run(*ssh, 'rm -rf -- ' + shlex.quote(upload))  # fixed generated /tmp path only


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    check = sub.add_parser('verify', help='Build/test committed source; creates a deployable bundle')
    check.add_argument('--revision', default='HEAD')
    check.add_argument('--check-only', action='store_true', help='Test the image without exporting a release archive')
    check.add_argument('--auction', action='store_true', help='Verify the SQL auction, scheduler and renderer')
    check.add_argument('--recovery', action='store_true', help='Include rollback and backup restoration in the same rehearsal')
    for action in ('deploy', 'status', 'rollback'):
        command = sub.add_parser(action)
        command.add_argument('--host', required=True)
        command.add_argument('--root', default='/opt/gruk')
        if action in ('deploy', 'rollback'):
            command.add_argument('--skip-backup', action='store_true',
                                 help='Disposable demo data: skip SQL backup and download; does not reset data')
        if action == 'deploy':
            command.add_argument('bundle')
            command.add_argument('--migrate', action='store_true', help='Authorize a forward schema upgrade')
        if action == 'rollback':
            command.add_argument('--to', required=True, help='Recorded release ID from status')
    args = parser.parse_args()
    if args.action == 'verify':
        verify(args.revision, args.check_only, auction=args.auction, recovery=args.recovery)
    else:
        remote(args)


if __name__ == '__main__':
    main()
