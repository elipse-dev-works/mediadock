[Русская версия](README.ru.md)

# MediaDock

**Self-hosted WebUI & CLI media downloader powered by [yt-dlp](https://github.com/yt-dlp/yt-dlp) and [FFmpeg](https://ffmpeg.org/).**

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-WebUI-009688?logo=fastapi&logoColor=white)
![yt-dlp](https://img.shields.io/badge/engine-yt--dlp-FF3670)
![FFmpeg](https://img.shields.io/badge/media-FFmpeg-007808?logo=ffmpeg&logoColor=white)
![MIT License](https://img.shields.io/badge/license-MIT-blue)
![Release](https://img.shields.io/badge/release-v1.1.0-brightgreen)

![MediaDock demo](docs/demo.gif)

MediaDock puts format selection, playlist control, and a persistent download queue in one local interface. It runs on your computer and saves media to a folder you choose.

## Key features

- 🌐 **Broad site support.** Download from YouTube, TikTok, Instagram, Twitch, and other sites supported by yt-dlp.
- 📚 **Playlist and Mix control.** Inspect a link, then queue the current video, the first *N* entries, or every discovered entry. Each video has its own progress and cancel control.
- 🎚️ **Choose before downloading.** Preview title, thumbnail, duration, and available formats. Pick a reported resolution and download video with audio, video only, or MP3/M4A/Opus audio.
- ⏯️ **Resilient parallel queue.** Pause and resume individual jobs, run up to 16 at once, set a speed limit, and keep partial files for continuation. Temporary network failures retry with increasing delays. Queue state survives an app restart.
- 🗂️ **Local library and player.** Browse completed downloads in History, filter by media type, and see artwork and media type on each saved item. Video playback has in-frame controls, a smooth ambient glow, and an Up Next list beside the video. Theater mode enlarges the picture and moves the list below; fullscreen fills the display. Click outside the player or use the background button to keep audio or video playing in a compact, movable corner player. Choose its corner in Settings. Playback advances automatically through files of the same type, with an option to include all media. Audio uses cover art as its backdrop. Download a copy or delete individual files. A storage warning appears above 5 GB, and Clear downloads removes completed files while keeping history entries.
- 🎵 **Music metadata.** Audio exports embed available title, artist, and cover art into MP3, M4A, or Opus files.
- 🧰 **Local dependency manager.** Install yt-dlp and FFmpeg from the WebUI, check for new yt-dlp releases, and update yt-dlp with one click. FFmpeg can be reinstalled from the bundled `imageio-ffmpeg` package.
- 🍪 **Browser sessions.** Find the most recently modified Chrome, Edge, Brave, Opera, or Firefox cookie profile. Export once to a local file for Windows, or choose live browser access on Linux/macOS. Manual `cookies.txt` upload remains available.
- 🌓 **WebUI and CLI.** FastAPI serves a responsive interface with English/Russian language choices and System/Dark/Light themes. The `mediadock` command starts the WebUI; `mediadock --cli` opens the terminal interface.
- 🧩 **Browser extension.** A small MediaDock button appears beside supported players, while the toolbar popup works on any page supported by yt-dlp. Inspect real formats, choose a mode and resolution, then send a job to the local queue.

## See it in action

| Dark theme | Light theme |
| --- | --- |
| ![MediaDock dark theme](docs/preview-dark.png) | ![MediaDock light theme with inspected media](docs/preview-light.png) |

| Settings | Dependency manager |
| --- | --- |
| ![MediaDock settings](docs/settings.png) | ![MediaDock dependency manager](docs/dependencies.png) |

| Extension button on a demo media page | Toolbar popup |
| --- | --- |
| ![MediaDock extension button and format picker](docs/extension-button.png) | ![MediaDock browser toolbar popup](docs/extension-popup.png) |

The extension images use a demo page and mock format response; no account cookies or media downloads were involved.

The images and GIF can be recaptured with [`scripts/capture_docs.py`](scripts/capture_docs.py). On a Linux/macOS desktop after setup, run `.venv/bin/python -m pip install playwright`, `.venv/bin/python -m playwright install chromium`, then `.venv/bin/python scripts/capture_docs.py`. On Windows, use `.venv\Scripts\python.exe` in place of `.venv/bin/python`. The script uses a temporary config, queue, and download folder so personal files do not enter the documentation.

## Quick start

**Requirements:** Python 3.11+ and Git. An internet connection is needed for initial setup and media inspection. The setup script creates `.venv`, installs Python dependencies, registers the user-level `mediadock` command, and opens the WebUI.

### Linux / macOS

```bash
git clone https://github.com/elipse-dev-works/mediadock.git && cd mediadock
./start.sh
```

### Windows (PowerShell)

```powershell
git clone https://github.com/elipse-dev-works/mediadock.git; Set-Location mediadock
.\start.bat
```

After setup, run `mediadock` from a new terminal. The app opens at the address printed in the terminal, usually <http://127.0.0.1:8000>. If that port is busy, it tries the next available port. Press **Ctrl+C** to stop it. On Linux/macOS the launcher is installed in `~/.local/bin`; add that directory to `PATH` if your shell does not already include it. Windows setup adds `%LOCALAPPDATA%\MediaDock\bin` to the user `PATH` for new terminals.

`config.json` is created automatically on first launch. Use [config.example.json](config.example.json) as a reference; the live config is ignored by Git.

## Browser Extension

The [Manifest V3 extension](extension/) adds a MediaDock button near videos on YouTube, TikTok, Instagram, Twitch, and VK. Its toolbar popup works on any page supported by yt-dlp. It checks the actual available resolutions, lets you choose video with audio, video only, or MP3 audio, and sends one item to the local queue. A small toast shows progress on supported sites.

### Install in Chrome, Edge, Brave, or Opera

1. Download `mediadock-extension.zip` from the latest GitHub release and extract it. You should see an `extension/` folder containing `manifest.json`. If you cloned this repository, use its `extension/` folder directly.
2. Open the browser's extensions page: `chrome://extensions` for Chrome or Brave, `edge://extensions` for Edge, or `opera://extensions` for Opera.
3. Turn on **Developer mode**. Click **Load unpacked** and select the extracted `extension/` folder, not the ZIP file.
4. Pin MediaDock to the toolbar for quick access. After updating the files, click **Reload** on the extension card.

### Install temporarily in Firefox

**Firefox removes temporary add-ons on restart. Load MediaDock again after restarting the browser.** A permanent install in regular Firefox requires Mozilla signing.

1. Extract the release ZIP or use the repository's `extension/` folder.
2. Open `about:debugging#/runtime/this-firefox`, click **Load Temporary Add-on**, and select `extension/manifest.json`.
3. Find MediaDock under **Temporary Extensions** and pin its icon from Firefox's extensions menu. Repeat step 2 after restarting Firefox. This release does not include a signed add-on.

### Use it

1. Start the app with `mediadock` and leave the terminal open. The WebUI usually opens at **http://127.0.0.1:8000**. If that port is busy, the launcher uses another port up to 8019; the extension finds the running local MediaDock server automatically.
2. Open a supported media page. Click the in-page **MediaDock** button, or click the toolbar icon on any other yt-dlp-supported site.
3. Wait for format inspection, choose a mode and one of the reported resolutions, then click **Download**. The task appears in the WebUI queue; downloads are stored in the folder configured in MediaDock.
4. For a page that needs a logged-in session, enable **Use cookies from this tab** in the extension menu and try again. It is off by default. Cookies are sent to your local server for inspection and the selected task; the temporary cookie file lives under ignored `data/` and is removed when the task completes or is cancelled.

The setup scripts install the MediaDock app but do **not** install browser extensions. The extension requests access to websites for the toolbar popup and cookies for the optional session switch. Keep the local server bound to your own computer. If you see **Start MediaDock**, check that the app is running and reload the extension. The ZIP is for developer loading; the extension is not listed in browser stores.

Maintainers can regenerate the extension UI previews with `python3 scripts/capture_extension_docs.py` after installing Playwright Chromium. The script uses a demo page and mock API response; it never exports cookies or starts a download.

## CLI examples

```bash
mediadock --cli --help
mediadock --cli info 'https://www.youtube.com/watch?v=...'
mediadock --cli download 'https://www.youtube.com/watch?v=...' --resolution 720
mediadock --cli download 'https://example.com/video' --mode audio_only --audio-format mp3
```

CLI and WebUI share the same config, cookie mode, and download engine. The CLI requires an explicit video resolution; run `info` to see what the link offers. The WebUI provides the parallel queue and per-job pause/resume controls.

## How downloads and sessions work

- MediaDock keeps temporary streams and `.part` files in each job's `.work` folder. Pausing preserves them; resuming asks yt-dlp to continue. If a remote server does not support continuation, yt-dlp may need to restart that stream.
- The persistent queue and history live in `data/jobs.json`. Completed files remain in your chosen download folder until you remove them from History. Clear downloads removes completed files only; active and partial jobs remain available for resume. Canceling a job removes its unfinished files.
- Browser-imported cookies are written to `data/cookies.txt`; **this contains cookies for all sites in the selected browser profile**. On Unix, MediaDock restricts the file to the owner. `data/`, `private/`, `downloads/`, `bin/`, `.venv/`, and `config.json` are excluded from Git.
- On Windows, if a browser locks its database, close it briefly and click **Retry**. After a successful export, downloads read the cached file while the browser is open. Linux/macOS can also read directly from the selected browser for each download.
- A 48-hour reminder and authorization-error warning help you refresh cached cookies. YouTube may rotate account cookies sooner; see [yt-dlp's YouTube cookie guidance](https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies).

## Project layout

```text
app.py                    FastAPI routes and Server-Sent Events
cli.py                    Typer + Rich terminal interface
run.py                    WebUI launcher and --cli dispatch
install_launcher.py       User-level mediadock command installer
core/downloader.py        Shared yt-dlp and FFmpeg engine
core/queue.py             Persistent parallel queue
core/browser_cookies.py   Browser discovery and cookie export
core/extension_cookies.py Temporary per-job extension cookies
core/config.py            Local settings
static/                   WebUI, translations, and themes
extension/                Manifest V3 browser extension
scripts/capture_docs.py   Reproducible screenshots and GIF
```

## License and use

MediaDock is a self-hosted tool for personal use. Save media only when you have the right to do so and follow the terms of the source site. The project is released under the [MIT License](LICENSE).
