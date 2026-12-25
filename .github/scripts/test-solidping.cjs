const assert = require('node:assert/strict');
const { test } = require('node:test');
const fs = require('node:fs');
const http = require('node:http');
const { once } = require('node:events');
const { spawnSync } = require('node:child_process');
const app = '../../koningkoffie-solidping-agent/';
const { createProxy, route, filter } = require(app + 'docker-proxy.js.template');
const { health, page } = require(app + 'status.js.template');

test('only Docker ping, list and inspection are routed', () => {
  for (const verb of ['POST', 'DELETE', 'PUT', 'CONNECT', 'OPTIONS', 'PATCH']) {
    assert.equal(route(verb, '/containers/name/json'), null);
  }
  for (const path of ['/containers/../json', '/containers/%2e%2e/json', '/containers/name/logs',
    '/containers/name/archive', '/v1.44/containers/id/stats', '/exec/id/json', '/version',
    '/containers/name/export', '/images/json', '//containers/json', 'http://host/_ping']) {
    assert.equal(route('GET', path), null, path);
  }
  assert.equal(route('HEAD', '/containers/json'), null);
  assert.equal(route('GET', '/containers/coffee_1/json?size=true').path, '/containers/coffee_1/json');
  assert.equal(route('GET', '/v1.47/containers/abc123/json').kind, 'inspect');
  assert.equal(route('GET', '/containers/json?filters=secret').path, '/containers/json?all=true');
});

test('filter preserves missing health and stopped state', () => {
  const clean = filter('inspect', { Config: {}, State: { Running: false, Status: 'exited' } });
  assert.equal(clean.State.Running, false);
  assert.equal(clean.State.Health, undefined);
});

test('Unix socket forwards negotiation and filtered results, hides upstream errors', async t => {
  const dir = fs.mkdtempSync('/tmp/solidping-');
  const docker = dir + '/engine';
  const socketPath = dir + '/proxy';
  const seen = [];
  const engine = http.createServer((req, res) => {
    seen.push([req.method, req.url]);
    if (req.url === '/_ping') return res.writeHead(200, { 'API-Version': '1.47', OSType: 'linux' }).end('OK');
    if (req.url.includes('missing')) return res.writeHead(404).end('secret');
    if (req.url.includes('broken')) return res.end('secret');
    const data = req.url.includes('?all=true')
      ? [{ Id: '123', Names: ['/web'], State: 'running', Image: 'web:1', Labels: { secret: true }, Command: 'secret' }]
      : { Id: '123', Name: '/web', RestartCount: 2, Mounts: ['secret'],
          Config: { Image: 'web:1', Env: ['secret'] }, State: { Running: true, Status: 'running',
          StartedAt: '2026-01-01', Health: { Status: 'healthy', Log: [{ Output: 'secret' }] } } };
    res.end(JSON.stringify(data));
  });
  const proxy = createProxy(docker);
  t.after(() => {
    proxy.close();
    engine.close();
    fs.rmSync(dir, { recursive: true, force: true });
  });
  await once(engine.listen(docker), 'listening');
  await once(proxy.listen(socketPath), 'listening');
  async function send(method, path, status, body = '') {
    const req = http.request({ socketPath, path, method, agent: false, headers: { 'Content-Length': Buffer.byteLength(body) } });
    req.end(body);
    const [res] = await once(req, 'response');
    let text = '';
    for await (const chunk of res) text += chunk;
    assert.equal(res.statusCode, status);
    assert.doesNotMatch(text, /secret/);
    return { text, headers: res.headers };
  }
  assert.equal((await send('HEAD', '/_ping', 200)).headers['api-version'], '1.47');
  assert.equal((await send('GET', '/_ping', 200)).text, 'OK');
  const list = JSON.parse((await send('GET', '/v1.47/containers/json?all=1', 200)).text);
  assert.deepEqual(list[0].Names, ['/web']);
  assert.deepEqual(seen.at(-1), ['GET', '/v1.47/containers/json?all=true']);
  const info = JSON.parse((await send('GET', '/v1.47/containers/web/json', 200)).text);
  assert.equal(info.Config.Image, 'web:1');
  assert.equal(info.RestartCount, 2);
  assert.equal(info.State.Running, true);
  assert.deepEqual(info.State.Health, { Status: 'healthy' });
  await send('GET', '/containers/missing/json', 404);
  await send('GET', '/containers/broken/json', 502);
  const count = seen.length;
  await send('DELETE', '/containers/web', 403);
  await send('GET', '/containers/web/json', 403, 'body');
  assert.equal(seen.length, count);
});

test('unconfigured install waits, enrollment and restart always force agent mode', t => {
  const dir = fs.mkdtempSync('/tmp/solidping-');
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const script = fs.readFileSync(require.resolve(app + 'start.sh.template'), 'utf8')
    .replaceAll('/tools/busybox ', '').replaceAll('/data/', dir + '/')
    .replace('while true; do sleep 3600; done', 'exit 0')
    .replaceAll('/app/solidping', '/bin/echo "$SP_NODE_ROLE"');
  function run(token, arg = '') {
    const { status, stderr, stdout } = spawnSync('/bin/sh', ['-c', script, 'test', arg], {
      env: { PATH: process.env.PATH, SP_NODE_ROLE: 'all', SP_AGENT_ENROLLMENT_TOKEN: token },
      timeout: 2000, encoding: 'utf8'
    });
    assert.equal(status, 0, stderr);
    assert.doesNotMatch(stdout, /spe_test/);
    return stdout.trim();
  }
  assert.match(run(''), /Waiting/);
  assert.equal(run('', 'health'), '');
  assert.equal(run('spe_test'), 'agent serve');
  fs.writeFileSync(dir + '/agent-keys.json', 'dummy');
  assert.equal(run(''), 'agent serve');
  assert.match(run('', 'health'), /healthcheck/);
});

test('LAN discovery requires explicit opt-in and a nonempty allowlist', () => {
  const script = fs.readFileSync(require.resolve(app + 'start.sh.template'), 'utf8')
    .replaceAll('/tools/busybox ', '')
    .replaceAll('/app/solidping', '/bin/echo "$SP_AGENT_DISCOVERY_ENABLED" "${SP_AGENT_DISCOVERY_CIDRS:-none}"');
  function run(enabled, cidrs, arg = '') {
    const result = spawnSync('/bin/sh', ['-c', script, 'test', arg], {
      env: { PATH: process.env.PATH, SP_AGENT_ENROLLMENT_TOKEN: 'spe_test',
        SP_AGENT_DISCOVERY_ENABLED: enabled, SP_AGENT_DISCOVERY_CIDRS: cidrs },
      timeout: 2000, encoding: 'utf8'
    });
    assert.equal(result.status, 0, result.stderr);
    return result.stdout.trim();
  }
  assert.equal(run(), 'false none serve');
  assert.equal(run('false', 'invalid'), 'false none serve');
  for (const empty of [undefined, '', '  ', ' , , ']) {
    assert.equal(run('true', empty), 'false none serve');
  }
  const list = '192.0.2.0/28,198.51.100.0/28';
  assert.equal(run('true', list), 'true ' + list + ' serve');
  assert.equal(run('true', list, 'health'), 'true ' + list + ' healthcheck');
});

test('status only reports connected for a successful loopback probe', async t => {
  const original = global.fetch;
  t.after(() => { global.fetch = original; });
  global.fetch = async () => { throw Error('unreachable'); };
  assert.match(page(await health()), /Waiting for agent/);
  global.fetch = async () => new Response(null, { status: 503 });
  assert.match(page(await health()), /Disconnected/);
  global.fetch = async url => {
    assert.equal(url, 'http://127.0.0.1:4000/api/mgmt/health');
    return new Response(null, { status: 200 });
  };
  assert.match(page(await health()), /Connected/);
});
