"""Check local working-image recovery; this does not create an approved release bundle.

Run in a Linux Python/Docker CLI helper with the repository mounted read-only at
/source and a writable evidence directory at /evidence. The Docker socket must
refer to the local development engine. Only a fresh gruk-rehearsal-* project is
created; no existing database or public tunnel is selected.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time
from uuid import uuid4


FIXTURE = '''
import os, json, time
from uuid import uuid4
os.environ['APP_ENV']='development'
from gruk.auction import sql_backend as backend, deed_queue
from gruk.database.accounts import prepare_account
def sql(query,*args):
 with get_connection() as c:
  cur=c.execute(query,*args)
  rows=list(cur) if cur.description else []
  c.commit()
  return rows
event=sql('SELECT eventId FROM auction_event WHERE isOpen=1')[0][0]
actors=[]
for name in ('Recovery Alice','Recovery Bob'):
 with get_connection() as c:
  customer=c.execute('INSERT INTO customer(userid,isAdmin,isActive) OUTPUT INSERTED.customerId VALUES (?,0,1)',name).fetchone()[0]
  prepare_account(c.cursor(),name,uuid4().hex+uuid4().hex,False)
  c.commit()
 actors.append(dict(id=f'customer:{customer}',name=name,is_admin=False))
host=sql('SELECT customerId,userid FROM customer WHERE isAdmin=1 AND isActive=1')[0]
host=dict(id=f'customer:{host[0]}',name=host[1],is_admin=True)
for actor in [*actors,host]:
 sql("INSERT INTO auction_participant(eventId,customerId,elfCount,startingEars,balance) VALUES (?,?,'hundreds',100,100)",event,int(actor['id'].split(':')[1]))
def action(actor,kind,**extra):
 state=backend.get_room_state(actor)
 return backend.perform_action(actor,dict(action=kind,generation=state['generation'],request_id=uuid4().hex,**extra))
state=backend.get_room_state(host)
action(host,'settings',settings_revision=state['settings_revision'],settings=dict(difficulty='off',npc_round_funding=False,patron_enabled=False,gathering_seconds=3,intro_seconds=3,celebration_seconds=3,result_seconds=3))
for actor in actors:
 backend.update_presence(actor,dict(tab_id='recovery-tab-123',visible=True,generation=backend.get_room_state(actor)['generation']),'a'*64)
backend.tick()
for _ in range(2):
 if backend.get_room_state(actors[0])['phase']=='bidding': break
 sql('UPDATE auction_room SET deadline=DATEADD(second,-1,SYSUTCDATETIME()) WHERE eventId=?',event)
 backend.tick()
state=backend.get_room_state(actors[0])
assert state['phase']=='bidding'
for actor,amount in zip(actors,(5,10)):
 backend.place_bid(actor,dict(action='bid',generation=state['generation'],request_id=uuid4().hex,round_id=state['round']['id'],amount=amount))
sql('UPDATE auction_round SET bidStartedAt=DATEADD(second,-30,SYSUTCDATETIME()),bidDeadline=DATEADD(second,-1,SYSUTCDATETIME()) WHERE eventId=? AND isCurrent=1',event)
sql('UPDATE auction_room SET deadline=DATEADD(second,-1,SYSUTCDATETIME()) WHERE eventId=?',event)
backend.tick()
action(host,'grant_item',slug='wabbajack')
action(host,'pause')
# Let legitimate result/patron bookkeeping finish before taking the preservation
# snapshot. The host pause keeps the next lot from starting during recovery.
until=time.monotonic()+90
while backend.get_room_state(host)['phase']!='waiting':
 assert time.monotonic()<until,'Fixture result did not finish'
 backend.tick()
 time.sleep(.25)
assert backend.get_room_state(actors[0])['me']['balance']==100
assert backend.get_room_state(actors[1])['me']['balance']==90
assert len(backend.get_winnings(actors[1]))==1
assert len(backend.get_winnings(host))==1
assert deed_queue.claim() is not None
print(json.dumps(dict(awards=2,bids=2,winner_charge=10,jobs=dict(sql('SELECT status,COUNT(*) FROM auction_deed_render GROUP BY status')))))
'''


def snapshot(database='orders'):
    if database != 'orders' and not re.fullmatch(r'test_restore_[a-f0-9]{32}', database):
        raise ValueError('Snapshot only the fresh rehearsal or generated restore database')
    return f'''
import hashlib,json
from gruk.database.setup import STORE_TABLES,SUPPORT_TABLES
result={{}}
with get_connection({database!r}) as c:
 for table in sorted(set(STORE_TABLES+SUPPORT_TABLES)):
  rows=sorted(hashlib.sha256(repr(tuple(row)).encode()).hexdigest() for row in c.execute('SELECT * FROM ['+table+']'))
  result[table]=dict(rows=len(rows),sha256=hashlib.sha256(''.join(rows).encode()).hexdigest())
print(json.dumps(result))
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', help='Exact local sha256 image ID')
    parser.add_argument('--source', type=Path, default=Path('/source'))
    parser.add_argument('--evidence', type=Path, default=Path('/evidence'))
    args = parser.parse_args()
    if not re.fullmatch(r'sha256:[a-f0-9]{64}', args.image):
        parser.error('An immutable image ID is required')
    spec = importlib.util.spec_from_file_location('release_server', args.source / 'scripts/release-server.py')
    release = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(release)
    project = 'gruk-rehearsal-' + uuid4().hex[:12]
    root = (Path('/work') / project).resolve()
    root.mkdir(parents=True)
    evidence = args.evidence / project
    evidence.mkdir(parents=True)
    compose_file = root / 'compose.production.yaml'
    compose_text = (args.source / 'compose.production.yaml').read_text()
    compose_text = re.sub(r'^(  (?:sqlserver|app|scheduler|renderer|tunnel):)\s*$',
                          r'\1\n    cpuset: "0-3"', compose_text, flags=re.M)
    compose_file.write_text(compose_text)
    settings = dict(PUBLIC_HOST='localhost', TUNNEL_TOKEN='', AUCTION_BACKEND='sql', **{
        key: 'Recovery!' + secrets.token_urlsafe(36) for key in
        ('DB_ADMIN_PASSWORD', 'DB_APP_PASSWORD', 'DB_SCHEDULER_PASSWORD',
         'DB_RENDERER_PASSWORD', 'GRUK_PASSWORD', 'FLASK_SECRET_KEY')})
    environment = {key: value for key, value in os.environ.items() if key not in settings}
    env_file = root / '.env.production'
    env_file.write_text(''.join(f'{key}={value}\n' for key, value in settings.items()))
    env_file.chmod(0o600)
    override = root / 'image.json'
    release.write_json(override, {'services': {name: {'image': args.image}
                       for name in ('app', 'setup', 'scheduler', 'renderer')}})
    compose = ['docker', 'compose', '-p', project, '--profile', 'auction', '--env-file', str(env_file),
               '-f', str(compose_file), '-f', str(override)]
    tags = [project + ':broken', project + ':base']
    report = dict(project=project, image=args.image, checks=[],
                  scope='Local working-image recovery only; no verified commit bundle, live DNS or public tunnel',
                  source_sha256={name: release.digest(args.source / name) for name in
                                 ('scripts/release-server.py', 'compose.production.yaml', 'scripts/rehearse-auction-recovery.py')})
    try:
        # Keep the image addressable if another local build moves its original tag.
        release.run('docker', 'tag', args.image, tags[1])
        release.run(*compose, 'up', '-d', '--wait', '--wait-timeout', '180', 'sqlserver', env=environment)
        release.run(*compose, 'run', '--rm', '--no-deps', '-T', 'setup', env=environment)
        release.run(*compose, 'up', '-d', '--no-deps', '--no-build', '--wait', '--wait-timeout', '120',
                    'scheduler', 'renderer', 'app', env=environment)
        server = release.Server(root, project, private=True)
        with release.release_lock(root):
            original = server.current()['current']
            assert original['image'] == args.image and original['workers'] == ['scheduler', 'renderer']
            server.stop(original)
            report['fixture'] = json.loads(server.sql(original, FIXTURE, True))
            assert report['fixture']['jobs'] == {'pending': 1, 'working': 1}
            before = json.loads(server.sql(original, snapshot(), True))
            report['before'] = before

            def local_target(image):
                # Exercise activation of this exact working image without manufacturing
                # a commit or calling/weakening the production candidate admission gate.
                target = dict(original, id='working-copy-' + uuid4().hex[:12], image=image)
                directory = server.releases / target['id']
                directory.mkdir()
                shutil.copy2(compose_file, directory / 'compose.production.yaml')
                release.write_json(directory / 'release.json', target)
                return target

            candidate = local_target(args.image)
            server.activate(candidate)
            backup = server.current()['backup']
            report['checks'].append('Exact working image activates with supervised scheduler and renderer')
            deadline = time.monotonic() + 60
            while True:
                jobs = json.loads(server.sql(candidate,
                    "import json\nwith get_connection() as c:\n print(json.dumps(dict(c.execute('SELECT status,COUNT(*) FROM auction_deed_render GROUP BY status'))))\n", True))
                if jobs == {'ready': 2}:
                    break
                if time.monotonic() > deadline:
                    raise AssertionError('Saved pending/leased deeds did not recover within 60 seconds')
                time.sleep(2)
            report['checks'].append('Saved pending and abandoned leased deed jobs recover to ready')
            release.run('docker', 'build', '-t', tags[0], '-', input=
                        f'FROM {tags[1]}\nRUN rm /app/static/css/auction-room.css\n')
            broken = local_target(release.run('docker', 'image', 'inspect', tags[0], '--format', '{{.Id}}', capture=True))
            try:
                server.activate(broken)
                raise AssertionError('Missing required asset unexpectedly passed release smoke check')
            except RuntimeError as error:
                if 'Smoke check failed' not in str(error):
                    raise
            assert server.current()['current'] == candidate
            server.check(candidate)
            report['checks'].append('Actual broken-image smoke failure restores previous image without restoring SQL')
            server.activate(original)
            server.check(original)
            for service in ('app', 'scheduler', 'renderer'):
                assert release.run('docker', 'inspect', server.container(service), '--format', '{{.Image}}', capture=True) == args.image
            server.stop(original)
            after = json.loads(server.sql(original, snapshot(), True))
            report['after'] = after
            for table in ('customer', 'ordersummary', 'orderproduct', 'auction_participant',
                          'auction_bid', 'auction_award', 'auction_round', 'auction_request_receipt', 'auction_host_operation'):
                assert before[table] == after[table], 'Recovery changed durable data: ' + table
            report['checks'].append('Explicit rollback preserves accounts, shop orders, money, bids, awards and operation receipts')
            restore = 'test_restore_' + uuid4().hex
            server.sql(original,
                f"with get_connection('master',autocommit=True) as c:\n"
                f" rows=list(c.execute(\"RESTORE FILELISTONLY FROM DISK='/var/opt/mssql/{backup}'\"))\n"
                " moves=[]\n"
                f" for n,row in enumerate(rows):\n  moves.append(\"MOVE N'\"+row[0].replace(\"'\",\"''\")+\"' TO N'/var/opt/mssql/data/{restore}_\"+str(n)+\".dat'\")\n"
                f" cur=c.execute(\"RESTORE DATABASE [{restore}] FROM DISK='/var/opt/mssql/{backup}' WITH CHECKSUM,\"+', '.join(moves))\n"
                " while cur.nextset(): pass\n")
            restored = json.loads(server.sql(original, snapshot(restore), True))
            assert before == restored, 'Restored backup differs from stopped-writer snapshot'
            server.sql(original, f"with get_connection('master',autocommit=True) as c:\n c.execute('DROP DATABASE [{restore}]')\n")
            report['checks'].append('Real backup restored to separate disposable database; every known table count and content digest matches')
            report.update(schema=original['schema'], backup_sha256=release.digest(root / 'backups' / backup), restored=restored)
            # The backup contains only synthetic local rehearsal data and random accounts.
            shutil.copy2(root / 'backups' / backup, evidence / backup)
            shutil.copy2(root / 'backups' / (backup + '.sha256'), evidence / (backup + '.sha256'))
            report['passed'] = True
    finally:
        cleanup = subprocess.run([*compose, 'down', '-v', '--remove-orphans'], env=environment, check=False)
        report['cleanup_passed'] = cleanup.returncode == 0
        release.write_json(evidence / 'result.json', report)
        if cleanup.returncode == 0:
            env_file.unlink()
        for tag in tags:
            subprocess.run(['docker', 'image', 'rm', tag], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        if cleanup.returncode:
            raise RuntimeError('Disposable cleanup failed: ' + project)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
