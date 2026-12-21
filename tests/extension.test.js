const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {test} = require('node:test');

const root = path.join(__dirname, '..', 'extension');

test('manifest resources and platform scripts are present', () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(root, 'manifest.json'), 'utf8'));
  assert.equal(manifest.manifest_version, 3);
  assert.ok(manifest.background.service_worker);
  assert.ok(manifest.background.scripts.length);
  for (const file of [manifest.background.service_worker, ...manifest.background.scripts,
    manifest.action.default_popup, ...manifest.content_scripts[0].js,
    ...Object.values(manifest.icons)]) {
    assert.ok(fs.existsSync(path.join(root, file)), file);
  }
});

test('background sends current tab URL and cookies only when opted in', async () => {
  let listener;
  const requests = [];
  let cookieReads = 0;
  const context = {
    chrome: {
      runtime: {lastError: null, onMessage: {addListener(callback) { listener = callback; }}},
      tabs: {get(id, callback) { callback({id, url: 'https://www.youtube.com/watch?v=test'}); }},
      cookies: {getAll(_query, callback) { cookieReads++; callback([{name: 'session', value: 'secret', domain: '.youtube.com', path: '/'}]); }}
    },
    fetch: async (url, options) => {
      requests.push({url, options});
      if (url.endsWith('/api/health')) {
        if (!url.includes(':8001/')) throw new TypeError('Connection refused');
        return {ok: true, json: async () => ({ok: true, api_version: 6})};
      }
      return {ok: true, json: async () => url.endsWith('/api/info')
        ? {resolutions: [720]} : {jobs: [{id: 'a'.repeat(32)}]}};
    },
    AbortController, setTimeout, clearTimeout
  };
  vm.runInNewContext(fs.readFileSync(path.join(root, 'background.js'), 'utf8'), context);
  const send = message => new Promise(resolve => listener(message, {tab: {id: 7}}, resolve));
  assert.equal((await send({action: 'info', useCookies: false})).ok, true);
  assert.equal(cookieReads, 0);
  assert.deepEqual(JSON.parse(requests.find(request => request.url.endsWith('/api/info')).options.body).cookies, []);
  assert.equal((await send({action: 'download', useCookies: true, mode: 'video_audio', resolution: 720})).ok, true);
  assert.equal(cookieReads, 1);
  const downloadRequest = requests.find(request => request.url.endsWith('/api/download'));
  assert.equal(JSON.parse(downloadRequest.options.body).cookies[0].value, 'secret');
  assert.equal(downloadRequest.url, 'http://127.0.0.1:8001/api/download');
  assert.equal((await send({action: 'progress', jobId: 'a'.repeat(32)})).ok, true);
  assert.ok(requests.some(request => request.url === `http://127.0.0.1:8001/api/download/${'a'.repeat(32)}`));
});
