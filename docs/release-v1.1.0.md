# MediaDock v1.1.0 — Browser Extension

This release adds a Manifest V3 browser extension for Chrome, Edge, Brave, Opera, and Firefox. It connects to the local MediaDock server and places a quick download button near media on YouTube, TikTok, Instagram, Twitch, and VK. The toolbar popup works on any page supported by yt-dlp.

MediaDock also includes its full WebUI and CLI: a persistent parallel queue with pause, resume, retries, playlist selection, manual format picking, a local media library and player, cookie session import, dependency management, and English/Russian interface with light, dark, and system themes.

## Highlights

- Inspect the current page before downloading: preview its title, thumbnail, duration, and actual available resolutions.
- Choose video with audio, video only, or MP3 audio. Video resolution is selected from formats reported by yt-dlp.
- Add one item to the existing MediaDock queue and follow its progress from a small on-page toast or the toolbar popup.
- Optionally send cookies from the current tab to the local app for a logged-in download. This switch is off by default. Temporary cookies stay in ignored local `data/` storage and are removed after completion or cancellation.
- Clear instructions are shown if the MediaDock server is not running.

## Interface previews

| Extension button | Toolbar popup |
| --- | --- |
| ![MediaDock extension button on a demo page](https://github.com/elipse-dev-works/mediadock/blob/v1.1.0/docs/extension-button.png?raw=1) | ![MediaDock toolbar popup](https://github.com/elipse-dev-works/mediadock/blob/v1.1.0/docs/extension-popup.png?raw=1) |

These captures use a demo page and mock format data. No account cookies or media downloads were used.

## Install the extension

First install and start the MediaDock app. It usually opens at **http://127.0.0.1:8000**. If that port is busy, the launcher uses another port up to 8019; the extension finds the running local server automatically.

1. Download the attached `mediadock-extension.zip` and extract it. Select the **`extension/` folder** inside, not the ZIP file.
2. **Chrome / Edge / Brave / Opera:** open the browser's extensions page (`chrome://extensions`, `edge://extensions`, or `opera://extensions`), enable **Developer mode**, click **Load unpacked**, and select `extension/`. Pin MediaDock to the toolbar.
3. **Firefox:** open `about:debugging#/runtime/this-firefox`, click **Load Temporary Add-on**, and select `extension/manifest.json`. Pin the icon. Firefox temporary add-ons must be loaded again after each browser restart.
4. Open a media page, click the MediaDock button near the player or the toolbar icon, wait for format inspection, choose a mode and quality, then click **Download**.

The app setup scripts do not install browser extensions automatically. The extension is distributed for developer loading and is not yet published in browser stores. Its broad site permission allows the popup to inspect any yt-dlp-supported page; cookie access is used only after you enable the menu switch.

## Checks

The Python and JavaScript test suites cover the extension API, cookie isolation, queue handling, manifest resources, and background messaging. Browser UI screenshots and a manual test in each browser are recommended before distributing the extension through stores.
