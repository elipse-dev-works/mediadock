(() => {
  const root = document.getElementById('picker');
  const link = document.getElementById('webui');
  if (navigator.language.toLowerCase().startsWith('ru')) link.textContent = 'Открыть MediaDock WebUI ↗';
  let activeTabId = null;
  const getTabId = () => new Promise((resolve, reject) => {
    if (activeTabId !== null) { resolve(activeTabId); return; }
    chrome.tabs.query({active: true, currentWindow: true}, tabs => {
      if (chrome.runtime.lastError) { reject(new Error(chrome.runtime.lastError.message)); return; }
      activeTabId = tabs[0]?.id;
      if (!Number.isInteger(activeTabId)) reject(new Error('Open a media page in the active tab.'));
      else resolve(activeTabId);
    });
  });
  MediaDockMenu.mount(root, {getTabId, onClose: () => window.close()});
})();
