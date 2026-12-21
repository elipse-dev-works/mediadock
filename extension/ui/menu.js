/* Shared format picker for the in-page popover and toolbar popup. */
globalThis.MediaDockMenu = (() => {
  const ru = navigator.language.toLowerCase().startsWith('ru');
  const copy = ru ? {
    check: 'Проверка форматов…', title: 'Быстрая загрузка', quality: 'Качество', choose: 'Выберите качество',
    videoAudio: 'Видео + звук', videoOnly: 'Только видео', audioOnly: 'Только аудио · MP3',
    download: 'Скачать', queued: 'Добавлено в очередь MediaDock', offline: 'Запустите MediaDock (`mediadock` в терминале).',
    cookies: 'Использовать cookies этой вкладки', noFormats: 'Доступных форматов не найдено.',
    playlist: 'Для выбора видео из плейлиста откройте WebUI.', failed: 'Не удалось проверить ссылку.',
    complete: 'Загрузка готова', error: 'Ошибка загрузки', close: 'Закрыть', duration: 'Длительность'
  } : {
    check: 'Checking formats…', title: 'Quick download', quality: 'Quality', choose: 'Choose quality',
    videoAudio: 'Video + audio', videoOnly: 'Video only', audioOnly: 'Audio only · MP3',
    download: 'Download', queued: 'Added to the MediaDock queue', offline: 'Start MediaDock with `mediadock` in a terminal.',
    cookies: 'Use cookies from this tab', noFormats: 'No available formats found.',
    playlist: 'Open the WebUI to choose playlist items.', failed: 'Could not inspect this link.',
    complete: 'Download complete', error: 'Download failed', close: 'Close', duration: 'Duration'
  };

  function message(payload) {
    return new Promise((resolve, reject) => {
      chrome.runtime.sendMessage(payload, response => {
        const runtimeError = chrome.runtime.lastError;
        if (runtimeError) { reject(new Error(runtimeError.message)); return; }
        if (!response?.ok) { const error = new Error(response?.error || copy.failed); error.code = response?.code; reject(error); return; }
        resolve(response.data);
      });
    });
  }

  function qualityLabel(value) {
    if (value === 4320) return '8K · 4320p';
    if (value === 2160) return '4K · 2160p';
    return `${value}p`;
  }

  function mount(root, options = {}) {
    root.classList.add('md-menu');
    root.innerHTML = `<div class="md-menu-head"><span class="md-mark">▶</span><div><strong>MediaDock</strong><small>${copy.title}</small></div><button class="md-close" type="button" aria-label="${copy.close}">×</button></div>
      <div class="md-message" role="status"></div>
      <div class="md-preview" hidden><img alt=""><div><strong class="md-title"></strong><small class="md-duration"></small></div></div>
      <div class="md-choices" hidden><div class="md-modes" role="group" aria-label="Download mode">
        <button type="button" data-mode="video_audio">${copy.videoAudio}</button><button type="button" data-mode="video_only">${copy.videoOnly}</button><button type="button" data-mode="audio_only">${copy.audioOnly}</button></div>
        <label class="md-quality-label">${copy.quality}<select class="md-quality"><option value="">${copy.choose}</option></select></label>
        <button class="md-download" type="button" disabled>${copy.download} <span>↓</span></button></div>
      <label class="md-cookie-row"><input class="md-cookies" type="checkbox"><span>${copy.cookies}</span></label>
      <div class="md-progress" hidden><div class="md-progress-label"></div><div class="md-progress-track"><span></span></div></div>`;
    const query = selector => root.querySelector(selector);
    const status = query('.md-message');
    const preview = query('.md-preview');
    const choices = query('.md-choices');
    const quality = query('.md-quality');
    const downloadButton = query('.md-download');
    const progress = query('.md-progress');
    let info = null, mode = null, busy = false, destroyed = false, timer = null, serial = 0;
    const useCookies = () => query('.md-cookies').checked;
    const request = async (action, extra = {}) => {
      const tabId = await options.getTabId?.();
      return message({action, ...(tabId == null ? {} : {tabId}), useCookies: useCookies(), ...extra});
    };
    const setStatus = (text, kind = '') => { status.textContent = text; status.className = `md-message ${kind}`; };
    const updateButton = () => { downloadButton.disabled = !info || !mode || busy || (mode !== 'audio_only' && !quality.value) || (info.playlist && !info.playlist.current_available); };
    function selectMode(next) {
      mode = next;
      root.querySelectorAll('[data-mode]').forEach(button => button.classList.toggle('active', button.dataset.mode === next));
      query('.md-quality-label').hidden = next === 'audio_only';
      updateButton();
    }
    function renderInfo(data) {
      info = data;
      setStatus('');
      preview.hidden = false;
      query('.md-title').textContent = data.title || '';
      query('.md-duration').textContent = data.duration ? `${copy.duration}: ${Math.floor(data.duration / 60)}:${String(Math.floor(data.duration % 60)).padStart(2, '0')}` : '';
      const image = query('.md-preview img');
      try { const url = new URL(data.thumbnail); image.src = /^https?:$/.test(url.protocol) ? url.href : ''; }
      catch (_) { image.removeAttribute('src'); }
      image.hidden = !image.getAttribute('src');
      quality.replaceChildren(new Option(copy.choose, ''));
      for (const value of data.resolutions || []) quality.add(new Option(qualityLabel(value), String(value)));
      choices.hidden = false;
      root.querySelectorAll('[data-mode]').forEach(button => { button.disabled = !data.modes?.[button.dataset.mode]; });
      selectMode(['video_audio', 'video_only', 'audio_only'].find(key => data.modes?.[key]) || null);
      if (!mode) setStatus(copy.noFormats, 'md-error');
      if (data.playlist && !data.playlist.current_available) setStatus(copy.playlist, 'md-error');
    }
    async function inspect() {
      const requestSerial = ++serial;
      info = null; mode = null; busy = true; preview.hidden = true; choices.hidden = true;
      setStatus(copy.check, 'md-loading');
      try {
        const data = await request('info');
        if (!destroyed && requestSerial === serial) renderInfo(data);
      } catch (error) {
        if (!destroyed && requestSerial === serial) setStatus(error.code === 'offline' ? copy.offline : `${copy.failed} ${error.message}`, 'md-error');
      } finally { if (requestSerial === serial) { busy = false; updateButton(); } }
    }
    async function poll(jobId) {
      if (destroyed) return;
      try {
        const job = await request('progress', {jobId});
        if (destroyed) return;
        progress.hidden = false;
        query('.md-progress-label').textContent = job.status === 'done' ? copy.complete : job.status === 'error' ? copy.error : `${Math.round(job.percent || 0)}% · ${job.speed || '—'}`;
        query('.md-progress-track span').style.width = `${Math.max(0, Math.min(100, job.percent || 0))}%`;
        if (!['done', 'error', 'cancelled'].includes(job.status)) timer = setTimeout(() => poll(jobId), 1500);
      } catch (_) { if (!destroyed) timer = setTimeout(() => poll(jobId), 3000); }
    }
    query('.md-close').addEventListener('click', () => options.onClose?.());
    query('.md-cookies').addEventListener('change', inspect);
    query('.md-modes').addEventListener('click', event => { const button = event.target.closest('[data-mode]'); if (button && !button.disabled) selectMode(button.dataset.mode); });
    quality.addEventListener('change', updateButton);
    downloadButton.addEventListener('click', async () => {
      if (downloadButton.disabled) return;
      busy = true; updateButton();
      try {
        const data = await request('download', {mode, resolution: mode === 'audio_only' ? null : Number(quality.value)});
        setStatus(copy.queued, 'md-success');
        const jobId = data.jobs?.[0]?.id;
        if (jobId) { if (options.onQueued) options.onQueued(jobId); else poll(jobId); }
      } catch (error) { setStatus(error.code === 'offline' ? copy.offline : error.message, 'md-error'); }
      finally { busy = false; updateButton(); }
    });
    inspect();
    return {destroy() { destroyed = true; clearTimeout(timer); serial++; }, refresh: inspect};
  }
  return {mount, message, copy};
})();
