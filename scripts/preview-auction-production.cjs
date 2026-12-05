// Loopback-only browser access to an owned disposable production stack.
// This is a local review/fallback bridge, not the public Cloudflare tunnel.
const fs = require('node:fs'), path = require('node:path');
const http = require('node:http'), http2 = require('node:http2');
const crypto = require('node:crypto');
const {execFileSync} = require('node:child_process');
const [argument, portArgument = '5443'] = process.argv.slice(2);
const port = Number(portArgument);
if (!argument || !Number.isInteger(port) || port < 1024 || port > 65535) {
  throw Error('Use a generated rehearsal manifest and an optional local port (1024–65535)');
}
const file = path.resolve(argument), root = path.resolve(__dirname, '..', 'tmp');
const fixture = JSON.parse(fs.readFileSync(file, 'utf8'));
if (!/^gruk-auction-check-[a-f0-9]{12}$/.test(fixture.project)
    || path.dirname(file) !== path.join(root, fixture.project) || path.basename(file) !== 'manifest.json') {
  throw Error('Use a generated disposable-stack manifest');
}
const app = fixture.project + '-app-1';
const certificate = '/tmp/review-' + crypto.randomBytes(12).toString('hex');
let proxy;
let verification;
const sessions = new Set();
const hopHeaders = new Set(['connection', 'keep-alive', 'proxy-connection', 'transfer-encoding', 'upgrade']);
const forwarded = headers => Object.fromEntries(Object.entries(headers)
  .filter(([name]) => !name.startsWith(':') && !hopHeaders.has(name.toLowerCase())));
function docker(args) { return execFileSync('docker', args, {stdio: ['ignore', 'pipe', 'pipe']}); }
async function endpoint() {
  const current = JSON.parse(fs.readFileSync(file, 'utf8'));
  if (current.project !== fixture.project || current.image !== fixture.image
      || !Number.isInteger(current.port) || current.port < 1 || current.port > 65535) {
    throw Error('The rehearsal identity changed; restart the bridge after inspection');
  }
  // Recheck before forwarding browser credentials, including after a container
  // restart reassigns its port. This extra request is for review, not load tests.
  // Share an in-flight identity check across simultaneous asset requests, but
  // never reuse a completed check or one for a different published port.
  if (verification?.port === current.port) return verification.promise;
  const checking = {port: current.port};
  checking.promise = (async () => {
    const response = await fetch(`http://localhost:${current.port}/static/rehearsal-identity.txt`, {
      headers: {Host: 'localhost', 'CF-Connecting-IP': '127.0.0.1', 'X-Forwarded-Proto': 'https'},
      signal: AbortSignal.timeout(5000)
    });
    if (!response.ok || await response.text() !== fixture.project) throw Error('Rehearsal endpoint identity mismatch');
    return current.port;
  })().finally(() => { if (verification === checking) verification = null; });
  verification = checking;
  return checking.promise;
}
function cleanup() {
  try { docker(['exec', app, 'rm', '-f', certificate + '.key', certificate + '.crt']); } catch (_) { /* Container may be stopped. */ }
}
(async () => {
  await endpoint();
  docker(['exec', app, 'openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
    '-keyout', certificate + '.key', '-out', certificate + '.crt', '-days', '1',
    '-subj', '/CN=localhost', '-addext', 'subjectAltName=DNS:localhost,IP:127.0.0.1']);
  const credentials = {key: docker(['exec', app, 'cat', certificate + '.key']),
    cert: docker(['exec', app, 'cat', certificate + '.crt'])};
  cleanup(); // Keep the short-lived certificate/key only in this process.
  proxy = http2.createSecureServer({...credentials, allowHTTP1: true}, async (request, response) => {
    if (![ `localhost:${port}`, `127.0.0.1:${port}`].includes(request.headers[':authority'] || request.headers.host)) {
      response.writeHead(400); response.end('Use the printed localhost URL.'); return;
    }
    try {
      const upstreamPort = await endpoint();
      if (response.destroyed) return;
      const upstream = http.request({hostname: '127.0.0.1', port: upstreamPort, agent: false,
        path: request.url, method: request.method,
        headers: {...forwarded(request.headers), host: `localhost:${port}`,
          'cf-connecting-ip': '127.0.0.1', 'x-forwarded-proto': 'https'}}, result => {
        response.writeHead(result.statusCode, forwarded(result.headers)); result.pipe(response);
      });
      upstream.setTimeout(30000, () => upstream.destroy());
      upstream.on('error', () => { if (response.destroyed) return; if (!response.headersSent) response.writeHead(502); response.end('Local rehearsal is unavailable.'); });
      request.on('aborted', () => upstream.destroy()); request.pipe(upstream);
    } catch (_) { if (!response.destroyed) { response.writeHead(503); response.end('Refresh the rehearsal manifest before reconnecting.'); } }
  });
  proxy.on('session', session => { sessions.add(session); session.on('close', () => sessions.delete(session)); });
  await new Promise((resolve, reject) => { proxy.once('error', reject); proxy.listen(port, '127.0.0.1', resolve); });
  console.log(`Local production review: https://localhost:${port}`);
  console.log('This temporary localhost certificate is self-signed. It is not used for gruk.bid.');
  console.log(fixture.purpose === 'local-demo'
    ? 'Register customers normally. Gruk uses your existing private .env password.'
    : 'Register separate customers in browser profiles. The generated private Gruk password is in the rehearsal .env.production file.');
  console.log('Ctrl+C stops only this bridge; the disposable SQL data stays until the rehearsal stack is removed.');
  for (const signal of ['SIGINT', 'SIGTERM']) process.once(signal, () => {
    for (const session of sessions) session.destroy();
    proxy.close(); cleanup(); process.exitCode = 0;
  });
})().catch(error => { cleanup(); console.error(error.message); process.exitCode = 1; });
