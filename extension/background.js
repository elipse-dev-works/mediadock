/* Runs as a service worker in Chromium and an event page in Firefox. */
const MEDIA_DOCK_PORTS = Array.from({length: 20}, (_, index) => 8000 + index);
let mediaDockOrigin = null;
let discovery = null;

async function probePort(port) {
  const origin = `http://127.0.0.1:${port}`;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 1800);
  try {
    const response = await fetch(`${origin}/api/health`, {signal: controller.signal, cache: 'no-store'});
    if (!response.ok) throw new Error('Not MediaDock');
    const data = await response.json();
    if (data.ok !== true || !Number.isInteger(data.api_version)) throw new Error('Not MediaDock');
    return origin;
  } finally { clearTimeout(timeout); }
}

async function apiOrigin() {
  if (mediaDockOrigin) return mediaDockOrigin;
  if (!discovery) discovery = Promise.any(MEDIA_DOCK_PORTS.map(probePort))
    .then(origin => { mediaDockOrigin = origin; return origin; })
    .finally(() => { discovery = null; });
  try { return await discovery; }
  catch (_) {
    const offline = new Error('Start MediaDock with `mediadock` in a terminal.');
    offline.code = 'offline';
    throw offline;
  }
}

function browserCall(method, ...args) {
  return new Promise((resolve, reject) => {
    chrome[method.split('.')[0]][method.split('.')[1]](...args, result => {
      const error = chrome.runtime.lastError;
      if (error) reject(new Error(error.message));
      else resolve(result);
    });
  });
}

async function currentTab(message, sender) {
  const tabId = sender.tab?.id ?? message.tabId;
  if (!Number.isInteger(tabId)) throw new Error('No active browser tab.');
  const tab = await browserCall('tabs.get', tabId);
  const url = tab?.url || sender.tab?.url;
  if (!/^https?:\/\//i.test(url || '')) throw new Error('Open a media page in this tab.');
  return {id: tabId, url};
}

async function pageCookies(url) {
  const found = await browserCall('cookies.getAll', {url});
  if (found.length > 500) throw new Error('This page has too many cookies to send.');
  return found.map(cookie => ({
    name: cookie.name, value: cookie.value, domain: cookie.domain, path: cookie.path || '/',
    secure: !!cookie.secure, http_only: !!cookie.httpOnly,
    expiration_date: Number.isFinite(cookie.expirationDate) ? cookie.expirationDate : null
  }));
}

async function requestApi(path, options = {}, timeoutMs = 190000) {
  const origin = await apiOrigin();
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(origin + path, { ...options, signal: controller.signal });
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'MediaDock request failed.');
    return data;
  } catch (error) {
    if (error instanceof TypeError || error.name === 'AbortError') {
      mediaDockOrigin = null;
      const offline = new Error('Start MediaDock with `mediadock` in a terminal.');
      offline.code = 'offline';
      throw offline;
    }
    throw error;
  } finally { clearTimeout(timeout); }
}

async function handle(message, sender) {
  if (!message || !['info', 'download', 'progress'].includes(message.action)) throw new Error('Unknown action.');
  if (message.action === 'progress') {
    if (!/^[a-f0-9]{32}$/.test(message.jobId || '')) throw new Error('Invalid download ID.');
    return requestApi(`/api/download/${message.jobId}`, {}, 10000);
  }
  const tab = await currentTab(message, sender);
  const cookies = message.useCookies ? await pageCookies(tab.url) : [];
  if (message.action === 'info') {
    return requestApi('/api/info', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({url: tab.url, cookies})});
  }
  return requestApi('/api/download', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({url: tab.url, cookies, mode: message.mode, resolution: message.resolution,
                          audio_format: 'mp3', audio_quality: 'best'})});
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  handle(message, sender).then(data => sendResponse({ok: true, data}))
    .catch(error => sendResponse({ok: false, code: error.code || 'request', error: error.message}));
  return true;
});
