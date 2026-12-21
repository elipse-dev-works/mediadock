const $ = id => document.getElementById(id);
const state = { mode: 'video_audio', preview: null, inspectedUrl: '', inspection: null, inspectionSerial: 0, backendReady: false,
  jobs: [], dependencies: null, selectedDependency: 'yt-dlp', settings: null, lastAlert: '', lastSettingsMessage: null,
  browserData: null, browserError: '', browserModeTouched: false, seenAuthErrors: new Set(), storage: null, activeTab: 'queue', errorDetails: '', playerSerial: 0,
  playerCurrent: null, playerMode: null, playerAmbientHandle: null, playerResizeObserver: null,
  playerFit: null, playerQueueSignature: '', playerChromeTimer: null, playerAmbientResume: null,
  playerBackground: false, playerDockParent: null, playerMiniMedia: null, playerIgnoreClose: false, audioMetadataCache: {} };

async function api(path, options = {}) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) {
    const detail = data.detail || data.error || 'errorRequest';
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
  }
  return data;
}
function alertUser(message, details = '') {
  state.lastAlert = message || '';
  state.errorDetails = details;
  $('alertText').textContent = message ? (translations[language][message] ? t(message) : translateServerText(message)) : '';
  $('alertDetailsButton').classList.toggle('hidden', !details);
  $('alertDetails').textContent = details;
  $('alertDetails').classList.add('hidden');
  $('alert').classList.toggle('hidden', !message);
}
$('alertDetailsButton').addEventListener('click', () => $('alertDetails').classList.toggle('hidden'));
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
  const stack = $('previewStack');
  stack.querySelectorAll('.stack-card').forEach(card => card.remove());
  const otherItems = (media.playlist?.items || []).filter(item => item.url !== media.url).slice(0, 3);
  otherItems.reverse().forEach((item, index) => {
    const card = make('div', `stack-card stack-${3 - index}`);
    if (item.thumbnail) { const image = make('img'); image.src = item.thumbnail; image.alt = ''; card.append(image); }
    stack.prepend(card);
  });
  stack.classList.toggle('stacked', otherItems.length > 0);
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
      if (serial === state.inspectionSerial) alertUser('inspectFailed', error.message);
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
  const current = jobs.filter(job => !['done', 'cancelled'].includes(job.status));
  const history = jobs.filter(job => job.status === 'done' || job.status === 'cancelled');
  $('jobCount').textContent = String(current.length);
  $('historyCount').textContent = String(history.length);
  renderCards($('jobs'), current, false);
  renderCards($('historyJobs'), history.filter(job => $('historyFilter').value === 'all' || job.mode === $('historyFilter').value), true);
  if ($('playerDialog').open) renderPlayerQueue();
}
function renderCards(container, jobs, historical) {
  container.replaceChildren();
  if (!jobs.length) {
    const empty = make('div', 'empty-state');
    empty.append(make('span', '', historical ? '▤' : '↓'), make('strong', '', t(historical ? 'emptyHistory' : 'emptyTitle')), make('p', '', t(historical ? 'emptyHistoryText' : 'emptyText')));
    container.append(empty); return;
  }
  for (const job of jobs) {
    const mediaHistory = historical && job.status === 'done';
    const audioHistory = mediaHistory && job.mode === 'audio_only';
    const card = make('div', `job ${job.status}${mediaHistory ? ' history-media' : ''}`);
    const top = make('div', 'job-top'), main = make('div', 'job-main');
    const stored = state.storage?.items.find(item => item.id === job.id);
    if (mediaHistory) {
      const artwork = make('div', 'history-artwork');
      artwork.append(make('span', '', audioHistory ? '♫' : '▶'));
      if (audioHistory && job.files?.length) {
        const image = make('img'); image.alt = '';
        const fallback = fallbackArtwork(job);
        image.onerror = () => { if (fallback && image.src !== fallback) image.src = fallback; else image.remove(); };
        image.src = `/api/jobs/${job.id}/files/0/cover`;
        artwork.append(image);
      } else if (!audioHistory) {
        const cover = fallbackArtwork(job);
        if (cover) { const image = make('img'); image.alt = ''; image.src = cover; image.onerror = () => image.remove(); artwork.append(image); }
      }
      top.append(artwork);
    }
    main.append(make('span', 'job-title', translateServerText(job.title || job.url)));
    const artistNode = audioHistory ? make('span', 'job-artist', job.uploader || t('unknownAuthor')) : null;
    if (artistNode) main.append(artistNode);
    if (mediaHistory) main.append(make('span', 'history-kind', `${t('mediaType')}: ${t(audioHistory ? 'musicType' : job.mode === 'video_only' ? 'videoType' : 'videoSoundType')}`));
    main.append(make('span', 'job-source', job.url),
      make('div', 'job-sub', `${job.playlist_title ? `${translateServerText(job.playlist_title)} · #${job.playlist_index || '?'} · ` : ''}${mediaHistory ? '' : job.mode === 'audio_only' ? t('audio') + ' · ' : job.mode === 'video_only' ? t('videoOnly') + ' · ' : t('videoAudio') + ' · '}${job.mode === 'audio_only' ? job.audio_format.toUpperCase() + ' · ' + t('conversion') : job.resolution + 'p' + (job.resolution_is_cap ? ' ' + t('maximum') : '')}${stored ? ' · ' + formatBytes(stored.size) : ''}`));
    top.append(main, make('span', 'job-badge', translations[language][job.status] || job.status));
    const track = make('div', 'progress-track'), fill = make('div'); fill.style.width = `${Math.min(100, Math.max(0, job.percent || 0))}%`; track.append(fill);
    const bottom = make('div', 'job-bottom');
    const details = job.status === 'downloading' ? `${Math.round(job.percent || 0)}% · ${job.speed} · ${job.size} · ETA ${job.eta}` : job.status === 'error' ? t('downloadFailed') : job.deleted_at ? t('fileDeleted') : translateServerText(job.message);
    bottom.append(make('span', '', details));
    const actions = make('div', 'job-actions');
    if (job.status === 'done') {
      job.files.forEach((_, index) => {
        const link = make('a', '', index ? t('downloadFileN', {number: index + 1}) : t('downloadFile'));
        link.href = `/api/jobs/${job.id}/files/${index}`; actions.append(link);
        const play = make('button', '', t('playHere')); play.type = 'button';
        play.addEventListener('click', () => openPlayer(job, index)); actions.append(play);
      });
      if (job.files.length) {
        const folder = make('button', '', t('openFolder')); folder.type = 'button';
        folder.addEventListener('click', async () => { try { await api(`/api/jobs/${job.id}/open-folder`, { method: 'POST' }); } catch (e) { alertUser(e.message); } });
        actions.append(folder);
        const remove = make('button', 'cancel', t('deleteFile')); remove.type = 'button';
        remove.addEventListener('click', async () => {
          if (!confirm(t('confirmDeleteOne'))) return;
          try { await api(`/api/jobs/${job.id}/files`, {method: 'DELETE'}); await refreshStorage(); }
          catch (e) { alertUser(e.message); }
        }); actions.append(remove);
      }
    } else if (job.status === 'paused' || job.status === 'error') {
      if (job.status === 'error') { const show = make('button', '', t('showError')); show.type = 'button'; show.addEventListener('click', () => alertUser('downloadFailed', job.message)); actions.append(show); }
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
    if (artistNode && job.files?.length) {
      const metadata = state.audioMetadataCache[job.id] ||= api(`/api/jobs/${job.id}/files/0/metadata`).catch(() => null);
      metadata.then(details => { if (details && card.isConnected) artistNode.textContent = details.artist || job.uploader || t('unknownAuthor'); });
    }
  }
}
function fallbackArtwork(job) {
  if (job.thumbnail) return job.thumbnail;
  try {
    const url = new URL(job.url);
    if (['youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com'].includes(url.hostname)) {
      const id = url.searchParams.get('v');
      if (id && /^[\w-]{11}$/.test(id)) return `https://i.ytimg.com/vi/${id}/hqdefault.jpg`;
    }
    if (url.hostname === 'youtu.be' && /^[\w-]{11}$/.test(url.pathname.slice(1))) return `https://i.ytimg.com/vi/${url.pathname.slice(1)}/hqdefault.jpg`;
  } catch (_) { /* Keep the local artwork placeholder. */ }
  return '';
}
function playableFiles() {
  return state.jobs.filter(job => job.status === 'done' && job.files?.length)
    .sort((a, b) => (a.created_at || 0) - (b.created_at || 0))
    .flatMap(job => job.files.map((file, index) => ({job, index, file, key: `${job.id}:${index}`})))
    .filter(item => $('playerScope').value === 'all' || item.job.mode === state.playerMode);
}
function renderPlayerQueue() {
  const items = playableFiles();
  const signature = `${language}|${$('playerScope').value}|${state.playerCurrent}|${items.map(item => item.key + ':' + item.job.title).join('|')}`;
  if (signature === state.playerQueueSignature) return;
  state.playerQueueSignature = signature;
  const container = $('playerQueue');
  const scroll = container.scrollLeft;
  const previous = container.dataset.active;
  container.replaceChildren();
  $('playerQueueCount').textContent = t('filesCount', {count: items.length});
  const currentIndex = items.findIndex(item => item.key === state.playerCurrent);
  $('playerPrevious').disabled = currentIndex <= 0;
  $('playerNext').disabled = currentIndex < 0 || currentIndex >= items.length - 1;
  for (const item of items) {
    const button = make('button', `player-queue-item${item.key === state.playerCurrent ? ' active' : ''}`);
    button.type = 'button';
    const artwork = make('div', 'player-queue-thumb');
    const cover = fallbackArtwork(item.job);
    if (cover) { const img = make('img'); img.src = cover; img.alt = ''; artwork.append(img); }
    else artwork.append(make('span', '', item.job.mode === 'audio_only' ? '♫' : '▶'));
    const copy = make('div', 'player-queue-copy');
    copy.append(make('strong', '', item.job.title || item.file.split(/[\\/]/).pop()),
      make('small', '', item.job.mode === 'audio_only' ? t('audioOnly') : item.job.mode === 'video_only' ? t('videoOnly') : t('videoAudio')));
    button.append(artwork, copy);
    button.addEventListener('click', () => openPlayer(item.job, item.index));
    container.append(button);
  }
  container.dataset.active = state.playerCurrent || '';
  const active = container.querySelector('.player-queue-item.active');
  container.scrollLeft = active && previous !== state.playerCurrent
    ? active.offsetLeft - container.clientWidth / 2 + active.offsetWidth / 2 : scroll;
}
function playAdjacent(direction) {
  const items = playableFiles();
  const currentIndex = items.findIndex(item => item.key === state.playerCurrent);
  const next = items[currentIndex + direction];
  if (next) openPlayer(next.job, next.index);
}
function stopAmbient() {
  clearTimeout(state.playerChromeTimer);
  state.playerChromeTimer = null;
  if (state.playerAmbientHandle !== null) cancelAnimationFrame(state.playerAmbientHandle);
  state.playerAmbientHandle = null;
  state.playerResizeObserver?.disconnect();
  state.playerResizeObserver = null;
  state.playerFit = null;
  state.playerAmbientResume = null;
}
function fitVideoFrame(video, scene, frame, halo) {
  const width = video.videoWidth || 16;
  const height = video.videoHeight || 9;
  const edge = typeof document !== 'undefined' && document.fullscreenElement === scene ? 0
    : scene.closest('.theater-mode') ? 22
    : Math.min(56, Math.max(20, Math.floor(Math.min(scene.clientWidth, scene.clientHeight) * .07)));
  const availableWidth = Math.max(1, scene.clientWidth - edge * 2);
  const availableHeight = Math.max(1, scene.clientHeight - edge * 2);
  const scale = Math.min(availableWidth / width, availableHeight / height);
  frame.style.width = `${Math.floor(width * scale)}px`;
  frame.style.height = `${Math.floor(height * scale)}px`;
  if (halo) {
    halo.style.width = frame.style.width;
    halo.style.height = frame.style.height;
  }
}
function attachAmbient(video, canvas, scene, frame, halo) {
  state.playerFit = () => fitVideoFrame(video, scene, frame, halo);
  state.playerFit();
  video.addEventListener('loadedmetadata', state.playerFit);
  state.playerResizeObserver = new ResizeObserver(state.playerFit);
  state.playerResizeObserver.observe(scene);
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const context = canvas.getContext('2d', {alpha: false});
  if (!context) return;
  const paintFrame = () => {
    const insetX = video.videoWidth * .07;
    const insetY = video.videoHeight * .07;
    context.drawImage(video, insetX, insetY, video.videoWidth - insetX * 2, video.videoHeight - insetY * 2, 0, 0, canvas.width, canvas.height);
  };
  const serial = state.playerSerial;
  const schedule = () => {
    if (state.playerAmbientHandle !== null || serial !== state.playerSerial || !video.isConnected) return;
    state.playerAmbientHandle = requestAnimationFrame(paint);
  };
  state.playerAmbientResume = schedule;
  const paint = () => {
    if (serial !== state.playerSerial || !video.isConnected) return;
    state.playerAmbientHandle = null;
    if (state.playerBackground) return;
    if (video.readyState >= 2) {
      try { paintFrame(); }
      catch (_) { return; }
    }
    if (!video.paused) schedule();
  };
  video.addEventListener('play', schedule);
  video.addEventListener('seeked', () => {
    if (video.paused && video.readyState >= 2) {
      try { paintFrame(); } catch (_) {}
    }
  });
  schedule();
}
function formatPlayerTime(seconds) {
  if (!Number.isFinite(seconds)) return '0:00';
  const total = Math.floor(seconds);
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`;
}
const playerIcons = {
  play: '<path d="m8 5 12 7-12 7z"/>',
  pause: '<path d="M7 5h3v14H7zm7 0h3v14h-3z"/>',
  sound: '<path d="M3 9v6h4l5 4V5L7 9H3zm12-1a6 6 0 0 1 0 8m2-11a10 10 0 0 1 0 14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
  muted: '<path d="M3 9v6h4l5 4V5L7 9H3zm12 0 5 6m0-6-5 6" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
  theater: '<path d="M3 5h18v14H3z" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M7 8h10v8H7z"/>',
  fullscreen: '<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
};
function setPlayerIcon(button, name) { button.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">${playerIcons[name]}</svg>`; }
function buildVideoControls(media, scene) {
  const dialog = $('playerDialog');
  const controls = make('div', 'video-controls');
  const timeline = make('input', 'video-timeline');
  timeline.type = 'range'; timeline.min = '0'; timeline.max = '1000'; timeline.value = '0'; timeline.step = '1';
  timeline.setAttribute('aria-label', t('seek'));
  const row = make('div', 'video-control-row');
  const play = make('button', 'video-icon-button'); play.type = 'button'; play.setAttribute('aria-label', t('pausePlayback'));
  const mute = make('button', 'video-icon-button'); mute.type = 'button'; mute.setAttribute('aria-label', t('mute'));
  const volume = make('input', 'video-volume'); volume.type = 'range'; volume.min = '0'; volume.max = '1'; volume.step = '0.05'; volume.value = '1'; volume.setAttribute('aria-label', t('volume'));
  const time = make('span', 'video-time', '0:00 / 0:00');
  const spacer = make('span', 'video-control-spacer');
  const theater = make('button', 'video-icon-button video-theater-button'); theater.type = 'button'; theater.setAttribute('aria-label', t('theaterMode')); theater.title = t('theaterMode'); setPlayerIcon(theater, 'theater');
  const fullscreen = make('button', 'video-icon-button video-fullscreen-button'); fullscreen.type = 'button'; fullscreen.setAttribute('aria-label', t('fullscreen')); fullscreen.title = t('fullscreen'); setPlayerIcon(fullscreen, 'fullscreen');
  row.append(play, mute, volume, time, spacer, theater, fullscreen);
  controls.append(timeline, row);
  const showChrome = () => {
    if (state.playerBackground) return;
    dialog.classList.remove('chrome-hidden');
    clearTimeout(state.playerChromeTimer);
    if (!media.paused && !media.ended) state.playerChromeTimer = setTimeout(() => dialog.classList.add('chrome-hidden'), 3000);
  };
  const togglePlay = () => media.paused ? media.play().catch(() => {}) : media.pause();
  const syncPlay = () => {
    setPlayerIcon(play, media.paused ? 'play' : 'pause');
    play.setAttribute('aria-label', t(media.paused ? 'playPlayback' : 'pausePlayback'));
    showChrome();
  };
  const syncTime = () => {
    const duration = Number.isFinite(media.duration) ? media.duration : 0;
    timeline.value = duration ? String(Math.round(media.currentTime / duration * 1000)) : '0';
    timeline.style.setProperty('--played', `${Number(timeline.value) / 10}%`);
    time.textContent = `${formatPlayerTime(media.currentTime)} / ${formatPlayerTime(duration)}`;
  };
  const syncMute = () => { setPlayerIcon(mute, media.muted || media.volume === 0 ? 'muted' : 'sound'); mute.setAttribute('aria-label', t(media.muted ? 'unmute' : 'mute')); volume.value = media.muted ? '0' : String(media.volume); };
  play.addEventListener('click', togglePlay);
  media.addEventListener('click', togglePlay);
  media.addEventListener('play', syncPlay); media.addEventListener('pause', syncPlay); media.addEventListener('ended', syncPlay);
  media.addEventListener('timeupdate', syncTime); media.addEventListener('loadedmetadata', syncTime); media.addEventListener('volumechange', syncMute);
  timeline.addEventListener('input', () => { if (Number.isFinite(media.duration)) media.currentTime = Number(timeline.value) / 1000 * media.duration; syncTime(); showChrome(); });
  mute.addEventListener('click', () => { media.muted = !media.muted; showChrome(); });
  volume.addEventListener('input', () => { media.muted = false; media.volume = Number(volume.value); showChrome(); });
  theater.addEventListener('click', () => { dialog.classList.toggle('theater-mode'); theater.setAttribute('aria-label', t(dialog.classList.contains('theater-mode') ? 'defaultMode' : 'theaterMode')); theater.title = theater.getAttribute('aria-label'); requestAnimationFrame(() => state.playerFit?.()); showChrome(); });
  fullscreen.addEventListener('click', () => $('playerFullscreen').click());
  scene.addEventListener('pointermove', showChrome);
  scene.addEventListener('pointerleave', showChrome);
  scene.addEventListener('keydown', event => {
    if (['INPUT', 'BUTTON', 'SELECT'].includes(event.target.tagName)) return;
    if (event.code === 'Space' || event.code === 'KeyK') { event.preventDefault(); togglePlay(); }
    if (event.code === 'ArrowRight') { event.preventDefault(); media.currentTime = Math.min(media.duration || 0, media.currentTime + 5); }
    if (event.code === 'ArrowLeft') { event.preventDefault(); media.currentTime = Math.max(0, media.currentTime - 5); }
    if (event.code === 'KeyF') $('playerFullscreen').click();
    if (event.code === 'KeyT') theater.click();
    if (event.code === 'KeyM') mute.click();
    showChrome();
  });
  syncPlay(); syncTime(); syncMute();
  return controls;
}
const floatingPositions = ['bottom-right', 'bottom-left', 'top-right', 'top-left'];
function setFloatingPosition(position) {
  const selected = floatingPositions.includes(position) ? position : 'bottom-right';
  $('floatingPlayer').dataset.position = selected;
  savePreference('mediadock.floatingPosition', selected);
}
setFloatingPosition(readPreference('mediadock.floatingPosition'));
function movePlayerMedia(media, parent) {
  const wasPlaying = !media.paused && !media.ended;
  const time = media.currentTime;
  parent.append(media);
  const resume = () => {
    if (Number.isFinite(time) && time > 0 && Math.abs(media.currentTime - time) > 1) media.currentTime = time;
    if (wasPlaying) media.play().catch(() => {});
  };
  if (media.readyState === 0) {
    media.addEventListener('loadedmetadata', resume, {once: true});
    media.load();
  } else resume();
}
function syncFloatingPlayer() {
  const media = state.playerMiniMedia;
  if (!media || !state.playerBackground) return;
  for (const id of ['floatingPlay', 'floatingMobilePlay']) {
    $(id).textContent = media.paused ? '▶' : 'Ⅱ';
    $(id).setAttribute('aria-label', t(media.paused ? 'playPlayback' : 'pausePlayback'));
  }
  const duration = Number.isFinite(media.duration) ? media.duration : 0;
  $('floatingProgress').value = duration ? String(Math.round(media.currentTime / duration * 1000)) : '0';
  const items = playableFiles();
  const current = items.findIndex(item => item.key === state.playerCurrent);
  for (const id of ['floatingPrevious', 'floatingMobilePrevious']) $(id).disabled = current <= 0;
  for (const id of ['floatingNext', 'floatingMobileNext']) $(id).disabled = current < 0 || current >= items.length - 1;
}
function backgroundPlayer() {
  if (state.playerBackground || !state.playerCurrent) return;
  const dialog = $('playerDialog');
  const media = $('playerBody').querySelector('audio, video');
  if (!media) return;
  const job = state.jobs.find(item => state.playerCurrent.startsWith(`${item.id}:`));
  const isAudio = media.tagName === 'AUDIO';
  state.playerDockParent = media.parentElement;
  state.playerMiniMedia = media;
  state.playerBackground = true;
  const mini = $('floatingPlayer');
  mini.classList.toggle('audio-mode', isAudio);
  mini.classList.toggle('video-mode', !isAudio);
  $('floatingTitle').textContent = isAudio ? $('playerBody').querySelector('.audio-content h3')?.textContent || job?.title || '' : job?.title || $('playerTitle').textContent;
  $('floatingArtist').textContent = isAudio ? $('playerBody').querySelector('.audio-artist')?.textContent || job?.uploader || '' : job?.uploader || '';
  const artwork = $('floatingArtwork');
  artwork.hidden = !isAudio;
  artwork.onerror = null;
  if (isAudio && job) {
    const index = Number(state.playerCurrent.slice(job.id.length + 1));
    const fallback = fallbackArtwork(job);
    artwork.onerror = () => { if (fallback && artwork.src !== fallback) artwork.src = fallback; else artwork.hidden = true; };
    artwork.src = `/api/jobs/${job.id}/files/${index}/cover`;
  }
  media.controls = false;
  movePlayerMedia(media, $('floatingMedia'));
  media.addEventListener('play', syncFloatingPlayer);
  media.addEventListener('pause', syncFloatingPlayer);
  media.addEventListener('timeupdate', syncFloatingPlayer);
  media.addEventListener('loadedmetadata', syncFloatingPlayer);
  mini.hidden = false;
  if (state.playerAmbientHandle !== null) cancelAnimationFrame(state.playerAmbientHandle);
  state.playerAmbientHandle = null;
  dialog.classList.remove('fullscreen-mode', 'chrome-hidden');
  if (document.fullscreenElement === dialog || document.fullscreenElement === $('playerBody').querySelector('.video-scene')) document.exitFullscreen().catch(() => {});
  if (dialog.open) { state.playerIgnoreClose = true; dialog.close(); }
  syncFloatingPlayer();
}
function restorePlayer() {
  if (!state.playerBackground || !state.playerMiniMedia || !state.playerDockParent) return;
  const media = state.playerMiniMedia;
  state.playerBackground = false;
  movePlayerMedia(media, state.playerDockParent);
  media.controls = media.tagName === 'AUDIO';
  state.playerDockParent = null;
  state.playerMiniMedia = null;
  $('floatingPlayer').hidden = true;
  $('playerDialog').classList.remove('chrome-hidden');
  if (!$('playerDialog').open) $('playerDialog').showModal();
  renderPlayerQueue();
  requestAnimationFrame(() => { state.playerFit?.(); state.playerAmbientResume?.(); });
}
function dockNextWhenReady(media, serial) {
  const dock = () => { if (serial === state.playerSerial && !state.playerBackground) backgroundPlayer(); };
  if (media.readyState >= 2) dock();
  else {
    media.addEventListener('loadeddata', dock, {once: true});
    media.addEventListener('error', dock, {once: true});
  }
}
async function openPlayer(job, index) {
  const stayBackground = state.playerBackground;
  if (stayBackground) {
    state.playerMiniMedia?.pause();
    $('floatingMedia').replaceChildren();
    $('floatingPlayer').hidden = true;
    state.playerMiniMedia = null;
    state.playerDockParent = null;
    state.playerBackground = false;
  }
  const serial = ++state.playerSerial;
  stopAmbient();
  $('playerBody').querySelector('audio, video')?.pause();
  const file = job.files[index] || '';
  if (!file) return;
  state.playerCurrent = `${job.id}:${index}`;
  state.playerMode = job.mode;
  const isAudio = job.mode === 'audio_only' || /\.(mp3|m4a|opus|ogg|flac|wav)$/i.test(file);
  const media = make(isAudio ? 'audio' : 'video');
  media.controls = isAudio; media.autoplay = true; media.preload = 'metadata';
  media.src = `/api/jobs/${job.id}/files/${index}/view`;
  media.addEventListener('ended', () => { if ($('playerAutoNext').checked) playAdjacent(1); });
  $('playerDialog').classList.toggle('audio-dialog', isAudio);
  $('playerDialog').classList.toggle('video-dialog', !isAudio);
  $('playerDialog').classList.remove('chrome-hidden');
  $('playerTitle').textContent = isAudio ? t('musicPlayer') : job.title || file.split(/[\\/]/).pop();
  if (isAudio) {
    const atmosphere = make('div', 'audio-atmosphere');
    const atmosphereImage = make('img'); atmosphereImage.alt = ''; atmosphere.append(atmosphereImage);
    const card = make('div', 'audio-player');
    const artwork = make('div', 'audio-artwork');
    artwork.append(make('span', 'audio-artwork-fallback', '♫'));
    const image = make('img'); image.alt = t('albumArt');
    const fallbackUrl = fallbackArtwork(job);
    image.addEventListener('load', () => { artwork.classList.add('has-cover'); atmosphereImage.src = image.currentSrc; });
    image.addEventListener('error', () => {
      if (fallbackUrl && !image.dataset.fallback) { image.dataset.fallback = '1'; image.src = fallbackUrl; }
      else artwork.classList.remove('has-cover');
    });
    image.src = `/api/jobs/${job.id}/files/${index}/cover`;
    artwork.append(image);
    const content = make('div', 'audio-content');
    const eyebrow = make('span', 'audio-eyebrow', t('localAudio'));
    const title = make('h3', '', job.title || file.split(/[\\/]/).pop());
    const artist = make('p', 'audio-artist', job.uploader || t('unknownAuthor'));
    const album = make('p', 'audio-album hidden');
    const format = make('span', 'audio-format', file.split('.').pop().toUpperCase());
    const controls = make('div', 'audio-controls'); controls.append(media);
    content.append(eyebrow, title, artist, album, format, controls);
    card.append(artwork, content);
    $('playerBody').replaceChildren(atmosphere, card);
    if (!$('playerDialog').open && !stayBackground) $('playerDialog').showModal();
    renderPlayerQueue();
    if (stayBackground) dockNextWhenReady(media, serial);
    media.play().catch(() => {});
    try {
      const metadata = await api(`/api/jobs/${job.id}/files/${index}/metadata`);
      if (serial !== state.playerSerial) return;
      title.textContent = metadata.title || job.title || file.split(/[\\/]/).pop();
      artist.textContent = metadata.artist || job.uploader || t('unknownAuthor');
      if (state.playerBackground) { $('floatingTitle').textContent = title.textContent; $('floatingArtist').textContent = artist.textContent; }
      album.textContent = metadata.album || '';
      album.classList.toggle('hidden', !metadata.album);
    } catch (_) { album.classList.add('hidden'); }
    return;
  }
  const scene = make('div', 'video-scene');
  const frame = make('div', 'video-frame');
  const halo = make('div', 'ambient-halo');
  const canvas = make('canvas', 'ambient-canvas'); canvas.width = 96; canvas.height = 54;
  scene.tabIndex = 0;
  halo.append(canvas); frame.append(media);
  scene.append(halo, frame, buildVideoControls(media, scene));
  $('playerBody').replaceChildren(scene);
  attachAmbient(media, canvas, scene, frame, halo);
  if (!$('playerDialog').open && !stayBackground) $('playerDialog').showModal();
  renderPlayerQueue();
  if (stayBackground) dockNextWhenReady(media, serial);
  media.play().catch(() => {});
}
function closePlayer() {
  if (!state.playerCurrent && !state.playerBackground) return;
  state.playerSerial++;
  state.playerCurrent = null;
  stopAmbient();
  state.playerMiniMedia?.pause();
  $('floatingMedia').replaceChildren();
  $('floatingPlayer').hidden = true;
  state.playerMiniMedia = null;
  state.playerDockParent = null;
  state.playerBackground = false;
  $('playerBody').querySelector('audio, video')?.pause();
  $('playerBody').replaceChildren();
  $('playerScope').value = 'same';
  state.playerQueueSignature = '';
  $('playerDialog').classList.remove('fullscreen-mode', 'theater-mode', 'chrome-hidden');
  $('playerDialog').classList.remove('queue-collapsed');
  if (document.fullscreenElement === $('playerDialog') || document.fullscreenElement === $('playerBody').querySelector('.video-scene')) document.exitFullscreen().catch(() => {});
  if ($('playerDialog').open) $('playerDialog').close();
}
$('playerClose').addEventListener('click', closePlayer);
$('playerBackground').addEventListener('click', backgroundPlayer);
$('playerBackground').title = t('playInBackground');
$('playerDialog').addEventListener('close', () => { if (state.playerIgnoreClose) { state.playerIgnoreClose = false; return; } if (!state.playerBackground) closePlayer(); });
$('playerDialog').addEventListener('click', event => { if (event.target === $('playerDialog') && !$('playerDialog').classList.contains('fullscreen-mode')) backgroundPlayer(); });
$('playerDialog').addEventListener('cancel', event => { if (!$('playerDialog').classList.contains('fullscreen-mode')) { event.preventDefault(); backgroundPlayer(); } });
for (const id of ['floatingPlay', 'floatingMobilePlay']) $(id).addEventListener('click', () => { const media = state.playerMiniMedia; if (!media) return; if (media.paused) media.play().catch(() => {}); else media.pause(); });
for (const id of ['floatingPrevious', 'floatingMobilePrevious']) $(id).addEventListener('click', () => playAdjacent(-1));
for (const id of ['floatingNext', 'floatingMobileNext']) $(id).addEventListener('click', () => playAdjacent(1));
$('floatingProgress').addEventListener('input', () => { const media = state.playerMiniMedia; if (media && Number.isFinite(media.duration)) media.currentTime = Number($('floatingProgress').value) / 1000 * media.duration; });
$('floatingExpand').addEventListener('click', restorePlayer);
$('floatingClose').addEventListener('click', closePlayer);
$('floatingArtwork').addEventListener('click', restorePlayer);
$('playerScope').addEventListener('change', renderPlayerQueue);
$('playerPrevious').addEventListener('click', () => playAdjacent(-1));
$('playerNext').addEventListener('click', () => playAdjacent(1));
function syncQueueToggle() {
  const collapsed = $('playerDialog').classList.contains('queue-collapsed');
  $('playerQueueToggle').textContent = collapsed ? '⌃' : '⌄';
  $('playerQueueToggle').setAttribute('aria-label', t(collapsed ? 'showQueue' : 'hideQueue'));
}
$('playerQueueToggle').addEventListener('click', () => {
  $('playerDialog').classList.toggle('queue-collapsed');
  syncQueueToggle();
});
function syncFullscreenButton() {
  const expanded = $('playerDialog').classList.contains('fullscreen-mode') || document.fullscreenElement === $('playerBody').querySelector('.video-scene');
  $('playerFullscreen').textContent = expanded ? '⤡' : '⛶';
  $('playerFullscreen').setAttribute('aria-label', t(expanded ? 'exitFullscreen' : 'fullscreen'));
  const videoButton = $('playerBody').querySelector('.video-fullscreen-button');
  if (videoButton) { videoButton.setAttribute('aria-label', t(expanded ? 'exitFullscreen' : 'fullscreen')); videoButton.title = videoButton.getAttribute('aria-label'); }
}
$('playerFullscreen').addEventListener('click', async () => {
  const dialog = $('playerDialog');
  const scene = $('playerBody').querySelector('.video-scene');
  if (scene) {
    try {
      if (document.fullscreenElement === scene) await document.exitFullscreen();
      else await scene.requestFullscreen();
    } catch (error) { console.warn('Fullscreen is unavailable', error); }
    syncFullscreenButton();
    requestAnimationFrame(() => state.playerFit?.());
    return;
  }
  const expand = !dialog.classList.contains('fullscreen-mode');
  dialog.classList.toggle('fullscreen-mode', expand);
  syncFullscreenButton();
  syncQueueToggle();
  requestAnimationFrame(() => state.playerFit?.());
  if (expand && dialog.requestFullscreen) { try { await dialog.requestFullscreen(); } catch (_) { /* CSS fills the viewport. */ } }
  else if (!expand && document.fullscreenElement === dialog) { try { await document.exitFullscreen(); } catch (_) {} }
});
document.addEventListener('fullscreenchange', () => {
  if (document.fullscreenElement !== $('playerDialog')) {
    $('playerDialog').classList.remove('fullscreen-mode', 'queue-collapsed');
  }
  syncFullscreenButton();
  syncQueueToggle();
  requestAnimationFrame(() => state.playerFit?.());
});
function setTab(tab) {
  state.activeTab = tab;
  $('queueView').classList.toggle('hidden', tab !== 'queue');
  $('historyView').classList.toggle('hidden', tab !== 'history');
  $('queueTab').classList.toggle('active', tab === 'queue');
  $('historyTab').classList.toggle('active', tab === 'history');
  if (tab === 'history') refreshStorage().catch(() => {});
}
$('queueTab').addEventListener('click', () => setTab('queue'));
$('historyTab').addEventListener('click', () => setTab('history'));
$('historyFilter').addEventListener('change', () => renderJobs(state.jobs));
function formatBytes(bytes) {
  return bytes >= 1024 ** 3 ? `${(bytes / 1024 ** 3).toFixed(2)} GB` : `${(bytes / 1024 ** 2).toFixed(1)} MB`;
}
async function refreshStorage() {
  state.storage = await api('/api/storage');
  $('storageSize').textContent = formatBytes(state.storage.bytes);
  $('storageWarning').textContent = state.storage.warning ? t('storageWarning', {size: formatBytes(state.storage.bytes)}) : '';
  $('storageWarning').classList.toggle('hidden', !state.storage.warning);
  if (state.activeTab === 'history') renderJobs(state.jobs);
}
$('clearCache').addEventListener('click', async () => {
  if (!state.storage?.items.length || !confirm(t('confirmClear', {count: state.storage.items.length, size: formatBytes(state.storage.bytes)}))) return;
  try { await api('/api/jobs/finished/files', {method: 'DELETE'}); await refreshStorage(); }
  catch (e) { alertUser(e.message); }
});
setInterval(() => refreshStorage().catch(() => {}), 10000);
const events = new EventSource('/api/jobs/events');
events.onmessage = event => {
  try {
    const jobs = JSON.parse(event.data);
    const previouslyDone = new Set(state.jobs.filter(job => job.status === 'done').map(job => job.id));
    renderJobs(jobs);
    if (jobs.some(job => job.status === 'done' && !previouslyDone.has(job.id))) refreshStorage().catch(() => {});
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
  $('floatingPosition').value = $('floatingPlayer').dataset.position;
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
    setFloatingPosition($('floatingPosition').value);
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
    const updateAvailable = name === 'yt-dlp' && item.installed && data.latest.version && data.latest.version !== item.version;
    button.classList.toggle('ok', item.installed); button.classList.toggle('missing', !item.installed);
    button.classList.toggle('update-available', Boolean(updateAvailable));
    button.textContent = `${name} · ${item.installed ? name === 'yt-dlp' ? item.version : t('ready') : t('install').toLowerCase()}`;
    if (updateAvailable) button.textContent += ' · ' + t('updateNow');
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
    if (health.api_version !== 6) throw new Error('oldServer');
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
  if ($('playerDialog').open) renderPlayerQueue();
  syncFloatingPlayer();
  syncFullscreenButton();
  $('playerBackground').title = t('playInBackground');
  renderDependencyStatuses();
  renderDependencyDialog();
  if (state.settings) $('cookieStatus').textContent = state.settings.cookies_mode === 'browser_live' ? t('browserDirectReady') : state.settings.cookies_file ? t('cookiesReady') : t('cookiesMissing');
  renderBrowserCookies();
  if (state.lastAlert) alertUser(state.lastAlert, state.errorDetails);
  if (state.storage) $('storageWarning').textContent = state.storage.warning ? t('storageWarning', {size: formatBytes(state.storage.bytes)}) : '';
  if (state.lastSettingsMessage?.message) settingsMessage(state.lastSettingsMessage.message, state.lastSettingsMessage.error);
});
checkBackend();
refreshDependencies().catch(e => alertUser(e.message));
setTimeout(() => refreshDependencies().catch(() => {}), 3000);
refreshBrowserCookies().catch(() => {});
refreshStorage().catch(() => {});
setInterval(() => refreshBrowserCookies().catch(() => {}), 60000);
