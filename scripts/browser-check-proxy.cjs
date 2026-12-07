// Local browser diagnostics must release both sides of abandoned HTTP requests.
const http = require('node:http');
const https = require('node:https');

function browserCheckProxy({credentials, port, headers}) {
  const sockets = new Set(), upstreams = new Set();
  const server = https.createServer(credentials, (request, response) => {
    const upstream = http.request({hostname:'127.0.0.1', port:port(), agent:false,
      path:request.url, method:request.method, headers:{...request.headers, ...headers}}, result => {
      response.writeHead(result.statusCode, result.headers);
      result.pipe(response);
    });
    upstreams.add(upstream);
    upstream.on('close', () => upstreams.delete(upstream));
    upstream.on('error', () => {
      if (!response.headersSent) response.writeHead(502);
      response.end();
    });
    upstream.setTimeout(20000, () => upstream.destroy(Error('Diagnostic upstream timeout')));
    response.on('close', () => upstream.destroy());
    request.pipe(upstream);
  });
  server.on('connection', socket => {
    sockets.add(socket);
    socket.on('close', () => sockets.delete(socket));
  });
  return {server, async close() {
    const closed = new Promise((resolve, reject) => server.close(error => {
      if (error && error.code !== 'ERR_SERVER_NOT_RUNNING') reject(error);
      else resolve();
    }));
    for (const upstream of upstreams) upstream.destroy();
    for (const socket of sockets) socket.destroy();
    server.closeAllConnections();
    await closed;
  }};
}
module.exports = {browserCheckProxy};
