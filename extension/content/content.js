/* Small, isolated launcher for supported sites. The background owns all network requests. */
(() => {
  const styleUrl = chrome.runtime.getURL('ui/menu.css');
  const labels = navigator.language.toLowerCase().startsWith('ru')
    ? {queued: 'Добавлено в очередь MediaDock', done: 'Загрузка готова', failed: 'Ошибка загрузки'}
    : {queued: 'Added to the MediaDock queue', done: 'Download complete', failed: 'Download failed'};
  const selectors = {
    youtube: ['ytd-watch-metadata #top-level-buttons-computed', '#above-the-fold #top-level-buttons-computed', 'ytd-watch-metadata #actions'],
    tiktok: ['[data-e2e="video-player"]', '[data-e2e="browse-video-desc"]', '[data-e2e="video-detail"]'],
    instagram: ['article section', 'article header', 'main article'],
    twitch: ['.player-controls__right-control-group', '[data-a-target="player-controls"]', '.channel-info-content'],
    vk: ['.VideoPage__actions', '.video_box_controls', '.VideoActions']
  };
  const hostName = location.hostname.toLowerCase();
  const site = hostName.endsWith('youtube.com') ? 'youtube'
    : hostName.endsWith('tiktok.com') ? 'tiktok'
    : hostName.endsWith('instagram.com') ? 'instagram'
    : hostName.endsWith('twitch.tv') ? 'twitch'
    : hostName.endsWith('vk.com') || hostName.endsWith('vkvideo.ru') ? 'vk' : null;
  if (!site) return;

  function shadowHost(className) {
    const host = document.createElement('div');
    host.className = className;
    const shadow = host.attachShadow({mode: 'open'});
    const link = document.createElement('link');
    link.rel = 'stylesheet'; link.href = styleUrl;
    shadow.append(link);
    return {host, shadow};
  }

  const launcher = shadowHost('md-launcher-host');
  const button = document.createElement('button');
  button.type = 'button'; button.className = 'md-launcher';
  button.innerHTML = '<span class="md-launcher-mark">▶</span><span>MediaDock</span>';
  button.setAttribute('aria-label', 'MediaDock');
  button.setAttribute('aria-expanded', 'false');
  launcher.shadow.append(button);
  const popover = shadowHost('md-popover-host');
  const menu = document.createElement('div');
  popover.shadow.append(menu);
  const toast = shadowHost('md-toast-host');
  const toastBody = document.createElement('div');
  toastBody.className = 'md-toast';
  toast.shadow.append(toastBody);
  let menuHandle = null, toastTimer = null, toastJob = null, previousUrl = location.href;

  function closeMenu() {
    menuHandle?.destroy(); menuHandle = null;
    popover.host.remove();
    button.setAttribute('aria-expanded', 'false');
  }

  function positionPopover() {
    if (!popover.host.isConnected) return;
    const rect = launcher.host.getBoundingClientRect();
    const width = Math.min(360, window.innerWidth - 20);
    const left = Math.max(10, Math.min(window.innerWidth - width - 10, rect.left));
    const below = rect.bottom + 8;
    const popoverHeight = popover.host.getBoundingClientRect().height;
    popover.host.style.left = `${left}px`;
    popover.host.style.top = `${below + popoverHeight > window.innerHeight
      ? Math.max(10, rect.top - popoverHeight - 8) : below}px`;
  }

  function showToast(jobId) {
    toastJob = jobId;
    clearTimeout(toastTimer);
    toastBody.replaceChildren();
    const title = document.createElement('strong');
    title.textContent = labels.queued;
    const label = document.createElement('span');
    label.textContent = '0%';
    const track = document.createElement('div');
    track.className = 'md-progress-track';
    const fill = document.createElement('span');
    track.append(fill);
    toastBody.append(title, label, track);
    document.documentElement.append(toast.host);
    const poll = async () => {
      if (toastJob !== jobId) return;
      try {
        const job = await MediaDockMenu.message({action: 'progress', jobId});
        if (toastJob !== jobId) return;
        const percent = Math.max(0, Math.min(100, Number(job.percent) || 0));
        label.textContent = job.status === 'done' ? labels.done : job.status === 'error' ? labels.failed
          : `${Math.round(percent)}%${job.speed ? ` · ${job.speed}` : ''}`;
        fill.style.width = `${percent}%`;
        if (['done', 'error', 'cancelled'].includes(job.status)) toastTimer = setTimeout(() => toast.host.remove(), 6000);
        else toastTimer = setTimeout(poll, 1600);
      } catch (_) { toastTimer = setTimeout(poll, 3500); }
    };
    poll();
  }

  button.addEventListener('click', event => {
    event.stopPropagation();
    if (menuHandle) { closeMenu(); return; }
    document.documentElement.append(popover.host);
    positionPopover();
    button.setAttribute('aria-expanded', 'true');
    menuHandle = MediaDockMenu.mount(menu, {onClose: closeMenu, onQueued: showToast});
    requestAnimationFrame(positionPopover);
  });
  document.addEventListener('pointerdown', event => {
    if (menuHandle && !event.composedPath().includes(launcher.host) && !event.composedPath().includes(popover.host)) closeMenu();
  }, true);
  window.addEventListener('resize', positionPopover);
  window.addEventListener('scroll', positionPopover, true);
  new ResizeObserver(positionPopover).observe(menu);

  function placeLauncher() {
    if (location.href !== previousUrl) { previousUrl = location.href; closeMenu(); }
    if (site === 'youtube' && !/^\/watch\b|^\/shorts\//.test(location.pathname)) {
      launcher.host.remove(); return;
    }
    if (site === 'instagram' && !document.querySelector('article, video')) { launcher.host.remove(); return; }
    const target = selectors[site].map(selector => document.querySelector(selector)).find(Boolean);
    if (target) {
      launcher.host.classList.remove('md-fallback-host');
      launcher.host.style.cssText = '';
      if (launcher.host.parentElement !== target) target.append(launcher.host);
    } else if (document.querySelector('video')) {
      launcher.host.classList.add('md-fallback-host');
      launcher.host.style.cssText = 'right:16px;bottom:18px';
      if (!launcher.host.isConnected) document.documentElement.append(launcher.host);
    } else launcher.host.remove();
    positionPopover();
  }

  let scheduled = false;
  const schedule = () => {
    if (scheduled) return;
    scheduled = true;
    setTimeout(() => { scheduled = false; placeLauncher(); }, 350);
  };
  new MutationObserver(schedule).observe(document.documentElement, {childList: true, subtree: true});
  document.addEventListener('yt-navigate-finish', schedule);
  window.addEventListener('popstate', schedule);
  setInterval(() => { if (location.href !== previousUrl || !launcher.host.isConnected) schedule(); }, 1500);
  placeLauncher();
})();
