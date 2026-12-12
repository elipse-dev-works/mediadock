const $ = id => document.getElementById(id);
const state = { mode: 'video_audio', preview: null, inspectedUrl: '', inspection: null, inspectionSerial: 0, backendReady: false,
  jobs: [], dependencies: null, selectedDependency: 'yt-dlp', settings: null, lastAlert: '', lastSettingsMessage: null,
  browserData: null, browserError: '', browserModeTouched: false, seenAuthErrors: new Set() };

async function api(path, options = {}) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) {
    const detail = data.detail || data.error || 'errorRequest';
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
  }
  return data;
}
function alertUser(message) {
  state.lastAlert = message || '';
  $('alert').textContent = message ? (translations[language][message] ? t(message) : translateServerText(message)) : '';
  $('alert').classList.toggle('hidden', !message);
}
function links() {
  return $('urls').value.split(/\r?\n/).map(x => x.trim()).filter(Boolean);
}
function humanDuration(seconds) {
  if (!seconds) return t('unknownDuration');
  const h = Math.floor(seconds / 3600), m = Math.floor(seconds % 3600 / 60), s = Math.floor(seconds % 60);
  return h ? `${h}:${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}` : `${m}:${String(s).padStart(2,'0')}`;
}
function populateResolutions(resolutions) {
  const select = $('resolution');
  select.replaceChildren();
  const prompt = document.createElement('option');
  prompt.value = ''; prompt.textContent = resolutions.length ? t('chooseQuality') : state.preview ? t('noVideoFormats') : t('inspectLinkFirst');
  prompt.disabled = Boolean(resolutions.length); prompt.selected = true; select.append(prompt);
  for (const height of resolutions) {
    const option = document.createElement('option'); option.value = String(height); option.textContent = `${height}p`; select.append(option);
  }
}
function resetInspection() {
  state.preview = null;
  state.inspectedUrl = '';
  state.inspectionSerial += 1;
  $('preview').classList.add('hidden');
  $('playlistPanel').classList.add('hidden');
  $('qualityHint').textContent = t('qualityAfterInspection');
  populateResolutions([]);
}
function updateQualityHint() {
  const playlist = state.preview?.playlist;
  const selected = document.querySelector('input[name="playlistMode"]:checked')?.value || 'current';
  $('qualityHint').textContent = playlist && selected !== 'current'
    ? t('qualityPlaylistHint')
    : t('qualityHint');
}
function showPreview(media, url) {
  state.preview = media;
  state.inspectedUrl = url;
  $('thumb').src = media.thumbnail || '';
  $('source').textContent = media.extractor || new URL(url).hostname;
  $('mediaTitle').textContent = translateServerText(media.title);
  $('mediaDetails').textContent = `${media.uploader || t('unknownAuthor')} · ${humanDuration(media.duration)} · ${t('formatsCount', {count: media.formats.length})}`;
  const selectedResolution = $('resolution').value;
  populateResolutions(media.resolutions);
  if (media.resolutions.map(String).includes(selectedResolution)) $('resolution').value = selectedResolution;
  $('preview').classList.remove('hidden');
  const playlist = media.playlist;
  $('playlistPanel').classList.toggle('hidden', !playlist);
  if (playlist) {
    const hasEntries = playlist.items?.length > 0;
    $('playlistTitle').textContent = translateServerText(playlist.title);
    $('playlistCount').textContent = hasEntries ? t('videosCount', {count: playlist.count}) : t('listUnavailable');
    $('playlistDescription').textContent = playlist.error ? translateServerText(playlist.error) : t('playlistDescription');
    $('playlistCurrent').disabled = !playlist.current;
    $('playlistCurrent').checked = Boolean(playlist.current);
    $('playlistFirst').disabled = !hasEntries;
    $('playlistFirst').checked = !playlist.current && hasEntries;
    $('playlistAll').disabled = !hasEntries;
    $('playlistAll').checked = false;
    $('firstCount').disabled = !hasEntries;
    $('firstCount').max = String(Math.max(1, playlist.count));
    $('firstCount').value = String(Math.max(1, Math.min(3, playlist.count)));
  }
  updateQualityHint();
}
async function inspectUrl() {
  if (!state.backendReady) return null;
  const first = links()[0];
  if (!first) { alertUser('errorNoLink'); return null; }
  if (state.inspectedUrl === first && state.preview) return state.preview;
  if (state.inspection?.url === first) return state.inspection.promise;
  const serial = ++state.inspectionSerial;
  alertUser(''); $('inspectButton').disabled = true; $('inspectButton').textContent = t('inspecting');
  const promise = (async () => {
    try {
      const media = await api('/api/inspect', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url: first }) });
      if (serial !== state.inspectionSerial || links()[0] !== first) return null;
      showPreview(media, first);
      return media;
    } catch (error) {
      if (serial === state.inspectionSerial) alertUser(error.message);
      if (/sign in|login required|confirm you.*not a bot/i.test(error.message)) refreshBrowserCookies().catch(() => {});
      return null;
    } finally {
      if (state.inspection?.url === first) state.inspection = null;
      $('inspectButton').disabled = false; $('inspectButton').textContent = t('inspect');
    }
  })();
  state.inspection = { url: first, promise };
  return promise;
}
function setMode(mode) {
  state.mode = mode;
  document.querySelectorAll('.mode').forEach(button => button.classList.toggle('selected', button.dataset.mode === mode));
  $('resolutionGroup').classList.toggle('hidden', mode === 'audio_only');
  $('audioFormatGroup').classList.toggle('hidden', mode !== 'audio_only');
  $('audioQualityGroup').classList.toggle('hidden', mode !== 'audio_only');
}
document.querySelectorAll('.mode').forEach(button => button.addEventListener('click', () => setMode(button.dataset.mode)));
$('inspectButton').addEventListener('click', inspectUrl);
$('resolution').addEventListener('focus', () => { if (state.inspectedUrl !== links()[0]) inspectUrl(); });
let inspectTimer;
$('urls').addEventListener('input', () => {
  if (state.inspectedUrl !== links()[0]) resetInspection();
  clearTimeout(inspectTimer);
  if (links()[0]?.startsWith('http')) inspectTimer = setTimeout(inspectUrl, 800);
});
document.querySelectorAll('input[name="playlistMode"]').forEach(input => input.addEventListener('change', updateQualityHint));
$('firstCount').addEventListener('focus', () => { $('playlistFirst').checked = true; updateQualityHint(); });

$('addButton').addEventListener('click', async () => {
  if (!state.backendReady) return;
  const urls = links();
  if (!urls.length) return alertUser('errorNoLink');
  alertUser(''); $('addButton').disabled = true;
  try {
    if (state.inspectedUrl !== urls[0]) await inspectUrl();
    if (!state.preview) return;
    if (state.mode !== 'audio_only' && !$('resolution').value) {
      alertUser('errorSelectResolution');
      $('resolution').focus();
      return;
    }
    const playlistMode = state.preview.playlist ? document.querySelector('input[name="playlistMode"]:checked').value : 'current';
    await api('/api/jobs', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
      urls, mode: state.mode, resolution: state.mode === 'audio_only' ? null : Number($('resolution').value),
      audio_format: $('audioFormat').value, audio_quality: $('audioQuality').value,
      playlist_mode: playlistMode, first_count: Number($('firstCount').value) || 1,
    }) });
    $('urls').value = '';
    resetInspection();
    $('queueSection')?.scrollIntoView({ behavior: 'smooth' });
  } catch (error) { alertUser(error.message); }
  finally { $('addButton').disabled = false; }
});

function make(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}
function renderJobs(jobs) {
  state.jobs = jobs;
  $('jobCount').textContent = String(jobs.length);
  const container = $('jobs'); container.replaceChildren();
  if (!jobs.length) {
    const empty = make('div', 'empty-state');
    empty.append(make('span', '', '↓'), make('strong', '', t('emptyTitle')), make('p', '', t('emptyText')));
    container.append(empty); return;
  }
  for (const job of jobs) {
    const card = make('div', `job ${job.status}`);
    const top = make('div', 'job-top'), main = make('div', 'job-main');
    main.append(make('span', 'job-title', translateServerText(job.title || job.url)), make('span', 'job-source', job.url),
      make('div', 'job-sub', `${job.playlist_title ? `${translateServerText(job.playlist_title)} · #${job.playlist_index || '?'} · ` : ''}${job.mode === 'audio_only' ? t('audio') + ' · ' + job.audio_format.toUpperCase() : job.mode === 'video_only' ? t('videoOnly') : t('videoAudio')} · ${job.mode === 'audio_only' ? t('conversion') : job.resolution + 'p' + (job.resolution_is_cap ? ' ' + t('maximum') : '')}`));
    top.append(main, make('span', 'job-badge', translations[language][job.status] || job.status));
    const track = make('div', 'progress-track'), fill = make('div'); fill.style.width = `${Math.min(100, Math.max(0, job.percent || 0))}%`; track.append(fill);
    const bottom = make('div', 'job-bottom');
    const details = job.status === 'downloading' ? `${Math.round(job.percent || 0)}% · ${job.speed} · ${job.size} · ETA ${job.eta}` : translateServerText(job.message);
    bottom.append(make('span', '', details));
    const actions = make('div', 'job-actions');
    if (job.status === 'done') {
      job.files.forEach((_, index) => {
        const link = make('a', '', index ? t('downloadFileN', {number: index + 1}) : t('downloadFile'));
        link.href = `/api/jobs/${job.id}/files/${index}`; actions.append(link);
      });
      const folder = make('button', '', t('openFolder')); folder.type = 'button';
      folder.addEventListener('click', async () => { try { await api(`/api/jobs/${job.id}/open-folder`, { method: 'POST' }); } catch (e) { alertUser(e.message); } });
      actions.append(folder);
    } else if (job.status === 'paused' || job.status === 'error') {
      const resume = make('button', '', t(job.status === 'error' ? 'retry' : 'resume')); resume.type = 'button';
      resume.addEventListener('click', async () => { try { await api(`/api/jobs/${job.id}/resume`, { method: 'POST' }); } catch (e) { alertUser(e.message); } });
      actions.append(resume);
      const cancel = make('button', 'cancel', t('cancel')); cancel.type = 'button';
      cancel.addEventListener('click', async () => { try { await api(`/api/jobs/${job.id}/cancel`, { method: 'POST' }); } catch (e) { alertUser(e.message); } });
      actions.append(cancel);
    } else if (!['cancelled', 'pausing'].includes(job.status)) {
      const pause = make('button', '', t('pause')); pause.type = 'button';
      pause.addEventListener('click', async () => { try { await api(`/api/jobs/${job.id}/pause`, { method: 'POST' }); } catch (e) { alertUser(e.message); } });
      actions.append(pause);
      const cancel = make('button', 'cancel', t('cancel')); cancel.type = 'button';
      cancel.addEventListener('click', async () => { try { await api(`/api/jobs/${job.id}/cancel`, { method: 'POST' }); } catch (e) { alertUser(e.message); } });
      actions.append(cancel);
    }
    bottom.append(actions); card.append(top, track, bottom); container.append(card);
  }
}
const events = new EventSource('/api/jobs/events');
events.onmessage = event => {
  try {
    const jobs = JSON.parse(event.data);
    renderJobs(jobs);
    for (const job of jobs) {
      if (job.status === 'error' && !state.seenAuthErrors.has(job.id) && /sign in|login required|confirm you.*not a bot/i.test(job.message || '')) {
        state.seenAuthErrors.add(job.id);
        refreshBrowserCookies().catch(() => {});
      }
    }
  } catch (error) { console.error(error); }
};

async function refreshSettings() {
  const settings = await api('/api/settings');
  state.settings = settings;
  $('downloadDir').value = settings.download_dir;
  $('speedLimit').value = settings.speed_limit_mbps;
  $('concurrency').value = settings.concurrent_downloads;
  $('cookieStatus').textContent = settings.cookies_mode === 'browser_live' ? t('browserDirectReady') : settings.cookies_file ? t('cookiesReady') : t('cookiesMissing');
  $('cookieDelete').classList.toggle('hidden', !settings.cookies_file);
  await refreshBrowserCookies();
}

function renderBrowserCookies() {
  const data = state.browserData;
  if (!data) return;
  const choices = $('browserSelect');
  const previous = choices.value;
  choices.replaceChildren();
  const auto = new Option(t('browserAuto'), 'auto'); choices.add(auto);
  data.browsers.forEach(browser => {
    const date = new Date(browser.modified_at * 1000).toLocaleString(language);
    choices.add(new Option(`${browser.name} · ${date}`, `${browser.browser}|${browser.profile}`));
  });
  if ([...choices.options].some(option => option.value === previous)) choices.value = previous;
  $('browserMode').querySelector('[value="browser_live"]').disabled = data.cookies.platform === 'Windows';
  if (!state.browserModeTouched) $('browserMode').value = data.cookies.mode === 'browser_live' && data.cookies.platform !== 'Windows' ? 'browser_live' : 'browser_cache';
  if (data.cookies.platform === 'Windows' && $('browserMode').value === 'browser_live') $('browserMode').value = 'browser_cache';
  $('browserImport').disabled = !data.browsers.length;
  $('browserImport').textContent = state.browserError ? t('browserRetry') : $('browserMode').value === 'browser_live' ? t('useLive') : t('importBrowser');
  const status = data.cookies;
  const date = status.updated_at ? new Date(status.updated_at * 1000).toLocaleString(language) : '';
  $('browserCookieStatus').textContent = state.browserError ? translateServerText(state.browserError)
    : status.mode === 'browser_live' ? t('browserDirectReady')
    : status.mode === 'browser_cache' && status.cached ? t('browserImported', {date})
    : data.browsers.length ? '' : t('browserNone');
  const missingCache = status.mode === 'browser_cache' && !status.cached;
  $('cookieWarning').textContent = missingCache ? t('cookieCacheMissing') : status.auth_warning ? t('cookieAuthWarning') : status.stale ? t('cookieStale') : '';
  $('cookieWarning').classList.toggle('hidden', !missingCache && !status.auth_warning && !status.stale);
}
async function refreshBrowserCookies() {
  state.browserData = await api('/api/settings/browsers');
  renderBrowserCookies();
}
$('browserMode').addEventListener('change', () => { state.browserModeTouched = true; state.browserError = ''; renderBrowserCookies(); });
$('browserImport').addEventListener('click', async () => {
  const button = $('browserImport');
  const data = state.browserData;
  if (!data?.browsers.length) return;
  const selected = data.browsers[choicesIndex()];
  button.disabled = true;
  button.textContent = t('installing');
  try {
    await api('/api/settings/browser-cookies', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({browser: selected.browser, profile: selected.profile, mode: $('browserMode').value})});
    state.browserError = '';
    state.browserModeTouched = false;
    await refreshSettings();
  } catch (error) {
    state.browserError = error.message;
    renderBrowserCookies();
  } finally { button.disabled = false; renderBrowserCookies(); }
});
function choicesIndex() {
  const selected = $('browserSelect').value;
  return selected === 'auto' ? 0 : Math.max(0, state.browserData.browsers.findIndex(browser => `${browser.browser}|${browser.profile}` === selected));
}
function settingsMessage(message, error = false) {
  state.lastSettingsMessage = {message, error};
  $('settingsMessage').textContent = message ? (translations[language][message] ? t(message) : translateServerText(message)) : '';
  $('settingsMessage').classList.toggle('hidden', !message);
  $('settingsMessage').classList.toggle('error', error);
}
$('settingsOpen').addEventListener('click', async () => { try { await refreshSettings(); settingsMessage(''); $('settingsDialog').showModal(); } catch (e) { alertUser(e.message); } });
$('settingsClose').addEventListener('click', () => $('settingsDialog').close());
$('browseDirectory').addEventListener('click', async () => {
  const button = $('browseDirectory');
  button.disabled = true;
  try {
    const result = await api('/api/settings/select-directory', { method: 'POST' });
    if (result.path) { $('downloadDir').value = result.path; settingsMessage('folderSelected'); }
  } catch (e) { settingsMessage(e.message, true); }
  finally { button.disabled = false; }
});
$('settingsForm').addEventListener('submit', async event => {
  event.preventDefault();
  try {
    await api('/api/settings', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
      download_dir: $('downloadDir').value.trim(), speed_limit_mbps: Number($('speedLimit').value), concurrent_downloads: Number($('concurrency').value),
    }) });
    settingsMessage('settingsSaved');
  } catch (e) { settingsMessage(e.message, true); }
});
$('cookieUpload').addEventListener('change', async () => {
  const file = $('cookieUpload').files[0]; if (!file) return;
  const form = new FormData(); form.append('file', file);
  try { await api('/api/settings/cookies', { method: 'POST', body: form }); await refreshSettings(); settingsMessage('cookiesConnected'); }
  catch (e) { settingsMessage(e.message, true); }
});
$('cookieDelete').addEventListener('click', async () => {
  try { await api('/api/settings/cookies', { method: 'DELETE' }); await refreshSettings(); settingsMessage('cookiesRemoved'); }
  catch (e) { settingsMessage(e.message, true); }
});

async function refreshDependencies(check = false) {
  const data = await api(check ? '/api/dependencies/check-update' : '/api/dependencies', { method: check ? 'POST' : 'GET' });
  state.dependencies = data;
  renderDependencyStatuses();
  renderDependencyDialog();
}
function renderDependencyStatuses() {
  if (!state.dependencies) return;
  const data = state.dependencies;
  for (const name of ['yt-dlp', 'ffmpeg']) {
    const item = data.dependencies[name], button = $(name === 'yt-dlp' ? 'ytdlpStatus' : 'ffmpegStatus');
    button.classList.toggle('ok', item.installed); button.classList.toggle('missing', !item.installed);
    button.textContent = `${name} · ${item.installed ? name === 'yt-dlp' ? item.version : t('ready') : t('install').toLowerCase()}`;
    if (name === 'yt-dlp' && item.installed && data.latest.version && data.latest.version !== item.version) button.textContent += ' · ' + t('update').toLowerCase();
  }
}
function renderDependencyDialog() {
  if (!state.dependencies) return;
  const name = state.selectedDependency, item = state.dependencies.dependencies[name];
  $('depDialogTitle').textContent = name === 'yt-dlp' ? t('engineYtdlp') : t('converterFfmpeg');
  $('depDescription').textContent = name === 'yt-dlp' ? t('ytdlpDescription') : t('ffmpegDescription');
  $('depCurrent').textContent = item.version || t('notInstalled');
  $('depLatest').textContent = name === 'yt-dlp' ? state.dependencies.latest.version || t('noData') : '—';
  const update = name === 'yt-dlp' && item.installed && state.dependencies.latest.version && state.dependencies.latest.version !== item.version;
  $('depAction').querySelector('span').textContent = item.installed && !update ? t('reinstall') : update ? t('update') : t('install');
  $('checkUpdate').classList.toggle('hidden', name !== 'yt-dlp');
}
for (const [id, name] of [['ytdlpStatus', 'yt-dlp'], ['ffmpegStatus', 'ffmpeg']]) {
  $(id).addEventListener('click', () => { state.selectedDependency = name; renderDependencyDialog(); $('dependencyDialog').showModal(); });
}
$('depClose').addEventListener('click', () => $('dependencyDialog').close());
$('checkUpdate').addEventListener('click', async () => { $('checkUpdate').textContent = t('checking'); try { await refreshDependencies(true); } catch (e) { alertUser(e.message); } finally { $('checkUpdate').textContent = t('updateCheck'); } });
$('depAction').addEventListener('click', async () => {
  $('depAction').disabled = true; $('depAction').querySelector('span').textContent = t('installing');
  try { await api(`/api/dependencies/${state.selectedDependency}/install`, { method: 'POST' }); await refreshDependencies(true); }
  catch (e) { $('dependencyDialog').close(); alertUser(e.message); }
  finally { $('depAction').disabled = false; renderDependencyDialog(); }
});

async function checkBackend() {
  try {
    const health = await api('/api/health');
    if (health.api_version !== 5) throw new Error('oldServer');
    state.backendReady = true;
    $('inspectButton').disabled = false;
    $('addButton').disabled = false;
  } catch (error) {
    state.backendReady = false;
    events.close();
    renderJobs([]);
    alertUser(error.message);
  }
}
document.addEventListener('mediadock:language', () => {
  if (state.preview) {
    const selectedMode = document.querySelector('input[name="playlistMode"]:checked')?.value;
    const firstCount = $('firstCount').value;
    showPreview(state.preview, state.inspectedUrl);
    const selectedInput = selectedMode && document.querySelector(`input[name="playlistMode"][value="${selectedMode}"]`);
    if (selectedInput && !selectedInput.disabled) selectedInput.checked = true;
    $('firstCount').value = firstCount;
    updateQualityHint();
  } else {
    populateResolutions([]);
    $('qualityHint').textContent = t('qualityAfterInspection');
  }
  renderJobs(state.jobs);
  renderDependencyStatuses();
  renderDependencyDialog();
  if (state.settings) $('cookieStatus').textContent = state.settings.cookies_mode === 'browser_live' ? t('browserDirectReady') : state.settings.cookies_file ? t('cookiesReady') : t('cookiesMissing');
  renderBrowserCookies();
  if (state.lastAlert) alertUser(state.lastAlert);
  if (state.lastSettingsMessage?.message) settingsMessage(state.lastSettingsMessage.message, state.lastSettingsMessage.error);
});
checkBackend();
refreshDependencies().catch(e => alertUser(e.message));
setTimeout(() => refreshDependencies().catch(() => {}), 3000);
refreshBrowserCookies().catch(() => {});
setInterval(() => refreshBrowserCookies().catch(() => {}), 60000);
