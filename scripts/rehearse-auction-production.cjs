// Isolated production-mode auction stack. Never uses the working SQL volume.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {execFile, spawn} = require('node:child_process');
const {promisify} = require('node:util');
const execute = promisify(execFile);
const repository = path.resolve(__dirname, '..');
const temporary = path.join(repository, 'tmp');
let privateValues = [];
const isolatedKeys = new Set(['PUBLIC_HOST','AUCTION_BACKEND','TUNNEL_TOKEN','DB_ADMIN_PASSWORD',
  'DB_APP_PASSWORD','DB_SCHEDULER_PASSWORD','DB_RENDERER_PASSWORD','GRUK_PASSWORD','FLASK_SECRET_KEY','COMPOSE_PROFILES','COMPOSE_FILE']);
const environment = Object.fromEntries(Object.entries(process.env).filter(([key])=>!isolatedKeys.has(key.toUpperCase())));

async function docker(args) {
  try {
    const result = await execute('docker', args, {cwd: repository, env: environment, maxBuffer: 8 * 1024 * 1024});
    return result.stdout.trim();
  } catch (error) {
    let detail = String(error.stderr || error.stdout || error.message);
    for (const value of privateValues) detail = detail.replaceAll(value, '<redacted>');
    throw Error(detail.slice(-5000));
  }
}

async function preview(file) {
  const keepParent = () => {};
  process.on('SIGINT', keepParent);
  try {
    await new Promise((resolve, reject) => {
      const child = spawn(process.execPath, [path.join(__dirname, 'preview-auction-production.cjs'), file], {stdio: 'inherit'});
      child.on('error', reject);
      child.on('exit', code => code === 0 ? resolve() : reject(Error('Demo browser bridge stopped; the stack is retained.')));
    });
  } finally { process.removeListener('SIGINT', keepParent); }
}

function load(file) {
  const absolute = path.resolve(file);
  const data = JSON.parse(fs.readFileSync(absolute, 'utf8'));
  if (!/^gruk-auction-check-[a-f0-9]{12}$/.test(data.project)
      || path.dirname(absolute) !== path.join(temporary, data.project)
      || path.basename(absolute) !== 'manifest.json') throw Error('Use a generated disposable-stack manifest');
  const root = path.dirname(absolute);
  const envPath = path.join(root, '.env.production');
  if (fs.existsSync(envPath)) privateValues = fs.readFileSync(envPath, 'utf8').split('\n')
    .filter(line => /PASSWORD=|SECRET_KEY=/.test(line)).map(line => {
      const value = line.slice(line.indexOf('=') + 1);
      return value.startsWith("'") && value.endsWith("'") ? value.slice(1, -1).replaceAll("\\'", "'") : value;
    });
  return {...data, root, envPath};
}

function compose(data) {
  return ['compose', '-p', data.project, '--profile', 'auction', '--env-file', data.envPath,
    '-f', path.join(repository, 'compose.production.yaml'), '-f', path.join(data.root, 'override.json')];
}

async function refreshEndpoint(data) {
  // Docker Desktop can reassign an automatic published port on restart. Resolve
  // it again and prove ownership before any caller sends fixture credentials.
  const mapping = await docker([...compose(data), 'port', 'app', '5000']);
  if (!/^127\.0\.0\.1:\d+$/.test(mapping)) throw Error('No verified loopback-only rehearsal port');
  const port = Number(mapping.split(':')[1]);
  for (let attempt = 0; attempt < 30; attempt++) {
    let response;
    try {
      response = await fetch('http://localhost:' + port + '/static/rehearsal-identity.txt',
        {headers: {Host: 'localhost', 'CF-Connecting-IP': '127.0.0.1', 'X-Forwarded-Proto': 'https'},
          signal: AbortSignal.timeout(1000)});
    } catch (_) { /* The replacement web workers may still be starting. */ }
    if (response?.ok) {
      if (await response.text() !== data.project) throw Error('Rehearsal endpoint identity mismatch on ' + mapping);
      const file = path.join(data.root, 'manifest.json');
      const manifest = JSON.parse(fs.readFileSync(file, 'utf8'));
      fs.writeFileSync(file, JSON.stringify({...manifest, port}, null, 2));
      data.port = port;
      return {project: data.project, port};
    }
    await new Promise(resolve => setTimeout(resolve, 1000));
  }
  throw Error('Disposable web endpoint did not become ready');
}

async function main() {
  const [requested, argument] = process.argv.slice(2);
  const demo = requested === 'demo';
  const action = demo ? 'start' : requested;
  if (action === 'start') {
    const image = argument || 'gruk-auction-production';
    let demoPassword;
    if (demo) {
      // Let Compose parse the existing private .env, including quoting. Capture
      // its configuration in memory; never print or log the resolved secrets.
      const local = JSON.parse(await docker(['compose', '-f', 'docker-compose.yml', 'config', '--format', 'json']));
      demoPassword = local.services.app.environment.GRUK_PASSWORD;
      if (!demoPassword || /^replace|^change/i.test(demoPassword) || /[\r\n]/.test(demoPassword)) throw Error('Set a private single-line GRUK_PASSWORD in .env first');
      if (!argument) {
        console.log('Building the current source for the local SQL demo.');
        await docker(['build', '-t', image, repository]);
      }
    }
    const imageId = await docker(['image', 'inspect', image, '--format', '{{.Id}}']);
    const project = 'gruk-auction-check-' + crypto.randomBytes(6).toString('hex');
    // Retain the exact image even when a later build moves the caller's tag.
    const imageTag = project + ':candidate';
    await docker(['tag', imageId, imageTag]);
    const root = path.join(temporary, project);
    fs.mkdirSync(root, {recursive: true});
    const settings = {PUBLIC_HOST: 'localhost', AUCTION_BACKEND: 'sql', TUNNEL_TOKEN: ''};
    for (const key of ['DB_ADMIN_PASSWORD','DB_APP_PASSWORD','DB_SCHEDULER_PASSWORD','DB_RENDERER_PASSWORD','GRUK_PASSWORD','FLASK_SECRET_KEY']) {
      settings[key] = 'Fixture!' + crypto.randomBytes(30).toString('hex');
    }
    if (demo) settings.GRUK_PASSWORD = demoPassword;
    privateValues = ['DB_ADMIN_PASSWORD','DB_APP_PASSWORD','DB_SCHEDULER_PASSWORD','DB_RENDERER_PASSWORD','GRUK_PASSWORD','FLASK_SECRET_KEY'].map(key => settings[key]);
    const envPath = path.join(root, '.env.production');
    fs.writeFileSync(envPath, Object.entries(settings).map(([key,value])=>
      `${key}=${demo && key === 'GRUK_PASSWORD' ? "'" + value.replaceAll("'", "\\'") + "'" : value}\n`).join(''), {mode: 0o600});
    const marker = path.join(root, 'rehearsal-identity.txt');
    fs.writeFileSync(marker, project);
    fs.writeFileSync(path.join(root, 'override.json'), JSON.stringify({services: {
      sqlserver: {cpuset: '0-3'},
      setup: {image: imageId},
      app: {image: imageId, cpuset: '0-3', ports: ['127.0.0.1::5000'],
        networks: ['database','ingress','rehearsal'], volumes: [marker + ':/app/static/rehearsal-identity.txt:ro']},
      scheduler: {image: imageId, cpuset: '0-3'},
      renderer: {image: imageId, cpuset: '0-3'},
      tunnel: {cpuset: '0-3'}
    }, networks: {rehearsal: {internal: false}}}, null, 2));
    const file = path.join(root, 'manifest.json');
    fs.writeFileSync(file, JSON.stringify({project, image: imageId, image_tag: imageTag, port: null,
      purpose: demo ? 'local-demo' : 'verification',
      cpu_budget: 'SQL, web, scheduler, renderer and tunnel share logical CPUs 0-3',
      cpu_count: 4,
      web_workers: 2,
      web_threads_per_worker: 64,
      web_worker_connections: 512,
      web_keepalive_seconds: 120,
      memory_budget_mib: 6528,
      scope: 'Disposable production topology; not final classroom capacity'}, null, 2));
    const data = load(file), command = compose(data);
    try {
      console.log('Starting isolated SQL Server with the droplet-sized service limits.');
      await docker([...command, 'up', '-d', '--wait', '--wait-timeout', '180', 'sqlserver']);
      console.log('Preparing only the isolated database and private runtime logins.');
      await docker([...command, 'run', '--rm', '--no-deps', '-T', 'setup']);
      console.log('Starting two web workers, the restricted scheduler and deed renderer.');
      await docker([...command, 'up', '-d', '--no-build', '--wait', '--wait-timeout', '120', 'scheduler', 'renderer', 'app']);
      await refreshEndpoint(data);
      console.log('Disposable production stack ready. Manifest: ' + path.relative(repository, file));
    } catch (error) {
      console.error('Setup failed; cleaning only this disposable project.');
      await docker([...command, 'down', '--volumes']);
      fs.unlinkSync(envPath);
      await docker(['image', 'rm', imageTag]);
      throw error;
    }
    if (demo) {
      console.log('Gruk uses your existing private .env password. Register customers normally.');
      console.log('Ctrl+C closes browser access and keeps this disposable demo for later.');
      console.log('Reopen: node scripts/rehearse-auction-production.cjs preview ' + path.relative(repository, file));
      console.log('Pause without losing data: node scripts/rehearse-auction-production.cjs pause ' + path.relative(repository, file));
      console.log('Remove this demo and its data: node scripts/rehearse-auction-production.cjs remove ' + path.relative(repository, file));
      await preview(file);
    }
    return;
  }
  if (!['status','refresh','check','pause','resume','preview','remove','stop'].includes(action) || !argument) throw Error('Usage: demo [image] | start [image] | status|refresh|check|pause|resume|preview|remove <manifest>');
  const data = load(argument), command = compose(data);
  if (action === 'preview') {
    await refreshEndpoint(data);
    await preview(path.resolve(argument));
  } else if (action === 'pause') {
    await docker([...command, 'stop']);
    console.log('Demo services stopped; accounts, bids and winnings retained. Use resume with this manifest.');
  } else if (action === 'resume') {
    await docker([...command, 'up', '-d', '--no-build', '--wait', '--wait-timeout', '180', 'sqlserver', 'scheduler', 'renderer', 'app']);
    await refreshEndpoint(data);
    console.log('Demo resumed with its saved data. Open it with preview and this manifest.');
  } else if (action === 'refresh') {
    console.log(JSON.stringify(await refreshEndpoint(data)));
  } else if (action === 'status') {
    console.log(await docker([...command, 'ps', '--format', 'json']));
  } else if (action === 'check') {
    // The suite creates its own test_run_* database. Start its base Flask app in
    // showcase mode; SQL fixtures select their own backend explicitly.
    console.log(await docker([...command, 'run', '--rm', '--no-deps', '-T',
      '-e', 'APP_ENV=development', '-e', 'AUCTION_BACKEND=showcase',
      '-v', repository + ':/checks:ro', 'setup', 'python', '/checks/scripts/check-release.py']));
  } else {
    await docker([...command, 'down', '--volumes']);
    fs.unlinkSync(data.envPath);
    if (data.image_tag === data.project + ':candidate') await docker(['image', 'rm', data.image_tag]);
    console.log('Disposable containers, database volume and generated credentials removed.');
  }
}

main().catch(error => { console.error(error.message); process.exitCode = 1; });
