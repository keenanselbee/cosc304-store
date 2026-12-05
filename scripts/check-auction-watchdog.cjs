// Destructive faults are restricted to a generated disposable production stack.
// Run after auction-renderer-browser.cjs leaves the room paused with NPCs off.
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const {execFile} = require('node:child_process'), {promisify} = require('node:util');
const execute = promisify(execFile), sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const file = path.resolve(process.argv[2]), fixture = JSON.parse(fs.readFileSync(file, 'utf8'));
assert.match(fixture.project, /^gruk-auction-check-[a-f0-9]{12}$/);
assert.equal(path.dirname(file), path.resolve('tmp', fixture.project));
const root = path.dirname(file), scheduler = fixture.project + '-scheduler-1', sqlserver = fixture.project + '-sqlserver-1';
const compose = ['compose', '-p', fixture.project, '--profile', 'auction', '--env-file', path.join(root, '.env.production'),
  '-f', 'compose.production.yaml', '-f', path.join(root, 'override.json')];
async function docker(args) { return (await execute('docker', args, {maxBuffer: 2 * 1024 * 1024})).stdout.trim(); }
async function inspect(name) { return JSON.parse(await docker(['inspect', name, '--format', '{{json .}}'])); }
async function fixtureSql(action) {
  return JSON.parse(await docker([...compose, 'run', '--rm', '--no-deps', '-T',
    '-e', 'APP_ENV=development', '-e', 'GRUK_REHEARSAL_ID=' + fixture.project,
    '-v', path.resolve('scripts/check-auction-watchdog.py') + ':/checks/watchdog.py:ro',
    'setup', 'python', '/checks/watchdog.py', action]));
}
async function healthy(restarts, seconds = 60) {
  const until = Date.now() + seconds * 1000;
  while (Date.now() < until) {
    const state = await inspect(scheduler);
    if (state.RestartCount >= restarts && state.State.Health?.Status === 'healthy') {
      try {
        await docker(['exec', scheduler, 'python', '-m', 'gruk.auction.scheduler', 'health']);
        return state;
      } catch (_) { /* Wait for fresh SQL health, not Docker's cached label. */ }
    }
    await sleep(1000);
  }
  throw Error('Scheduler failed to recover within the deadline');
}
(async () => {
  for (const name of [scheduler, sqlserver]) {
    const state = await inspect(name);
    assert.equal(state.Config.Labels['com.docker.compose.project'], fixture.project);
  }
  assert.equal((await inspect(scheduler)).Image, fixture.image);
  const evidence = {image: fixture.image, project: fixture.project, scope: 'Local disposable production stack; not live deployment'};
  let pausedSql = false;
  try {
    console.log('Waiting for the paused disposable room to finish its current result/sleep.');
    await fixtureSql('ready');
    await docker(['stop', scheduler]);
    evidence.accepted_bid = await fixtureSql('prepare');
    console.log('Saved a real bid; starting the scheduler and freezing only its worker.');
    await docker(['start', scheduler]);
    await healthy(0);
    const before = await inspect(scheduler);
    // Freeze only the worker, leaving its parent alive to exercise the watchdog.
    const freeze = "import os,signal; children=open('/proc/1/task/1/children').read().split(); workers=[int(pid) for pid in children if b'spawn_main' in open('/proc/'+pid+'/cmdline','rb').read()]; assert len(workers)==1,workers; os.kill(workers[0],signal.SIGSTOP); print(workers[0])";
    const started = Date.now();
    await docker(['exec', scheduler, 'python', '-c', freeze]);
    await sleep(4500);
    evidence.stale_health = await fixtureSql('unavailable');
    await healthy(before.RestartCount + 1, 45);
    evidence.frozen_worker_recovery_ms = Date.now() - started;
    evidence.after_restart = await fixtureSql('verify');
    console.log('Frozen worker recovered automatically; accepted bid settled once.');

    console.log('Interrupting disposable SQL for 15 seconds.');
    await docker(['pause', sqlserver]); pausedSql = true;
    await sleep(15000);
    await docker(['unpause', sqlserver]); pausedSql = false;
    await healthy(0);
    // Require a fresh SQL-backed health check, not Docker's previous status.
    await docker(['exec', scheduler, 'python', '-m', 'gruk.auction.scheduler', 'health']);
    evidence.after_sql_interruption = await fixtureSql('verify');
    const final = await inspect(scheduler);
    evidence.restarts = final.RestartCount;
    evidence.oom_killed = final.State.OOMKilled;
    fs.writeFileSync('tmp/auction-watchdog-recovery.json', JSON.stringify(evidence, null, 2));
    console.log(JSON.stringify(evidence));
  } finally {
    if (pausedSql) await docker(['unpause', sqlserver]);
    await docker(['start', scheduler]);
  }
})().catch(error => { console.error(error.message); process.exitCode = 1; });
