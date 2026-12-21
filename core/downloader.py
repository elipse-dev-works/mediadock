"""One yt-dlp based engine shared by the FastAPI queue and CLI."""

import json
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from .config import load_config
from .dependencies import executable


class PausedDownload(InterruptedError):
    """The user paused a task; its partial files must be preserved."""


def is_transient_error(error):
    message = str(error).lower()
    if any(code in message for code in ("403", "404", "410")) or is_auth_error(error):
        return False
    return any(phrase in message for phrase in (
        "timed out", "timeout", "temporary failure", "name resolution", "name or service not known",
        "network is unreachable", "connection refused", "connection reset", "connection aborted",
        "remote end closed", "server disconnected", "http error 429", "http error 500",
        "http error 502", "http error 503", "http error 504", "unable to download webpage",
        "failed to resolve", "no route to host", "connection broken", "tls handshake"))


def is_auth_error(error):
    message = str(error).lower()
    return any(phrase in message for phrase in ("sign in", "login required", "authentication required",
                                                 "confirm you are not a bot", "confirm you're not a bot", "confirm you’re not a bot",
                                                 "cookies are no longer valid", "not logged in"))


def validate_url(url):
    try:
        parsed = urlparse(url.strip())
        return parsed.scheme in ("http", "https") and bool(parsed.hostname) and not parsed.username and not parsed.password
    except (ValueError, AttributeError):
        return False


def _base_args(config=None):
    config = config or load_config()
    binary = executable("yt-dlp")
    if not binary:
        raise RuntimeError("yt-dlp не установлен. Установите его в панели зависимостей.")
    args = [binary, "--no-warnings", "--ignore-config"]
    if shutil.which("node"):
        args += ["--js-runtimes", "node"]
    elif shutil.which("bun"):
        args += ["--js-runtimes", "bun"]
    elif shutil.which("qjs"):
        args += ["--js-runtimes", "quickjs"]
    if config.get("cookies_mode") == "browser_live" and config.get("cookies_browser"):
        browser = config["cookies_browser"]
        profile = config.get("cookies_profile")
        args += ["--cookies-from-browser", f"{browser}:{profile}" if profile else browser]
    elif config.get("cookies_file"):
        args += ["--cookies", config["cookies_file"]]
    if executable("ffmpeg"):
        args += ["--ffmpeg-location", executable("ffmpeg")]
    return args


def _extract_json(url, flags, config=None):
    if not validate_url(url):
        raise ValueError("Введите корректную ссылку http или https.")
    result = subprocess.run(_base_args(config) + flags + ["--dump-single-json", "--skip-download", url],
                            capture_output=True, text=True, timeout=180)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip()[-800:] or "Не удалось получить сведения о медиа.")
    return json.loads(result.stdout)


def _media_from_info(info, url):
    if info.get("entries"):
        info = next((entry for entry in info["entries"] if entry), info)
    resolutions = sorted({int(f["height"]) for f in info.get("formats", [])
                          if f.get("height") and f.get("vcodec") not in (None, "none")}, reverse=True)
    formats = []
    for fmt in info.get("formats", []):
        if fmt.get("has_drm") or not fmt.get("format_id"):
            continue
        formats.append({"id": fmt["format_id"], "ext": fmt.get("ext"), "height": fmt.get("height"),
                        "fps": fmt.get("fps"), "vcodec": fmt.get("vcodec"), "acodec": fmt.get("acodec"),
                        "bitrate": fmt.get("tbr"), "size": fmt.get("filesize") or fmt.get("filesize_approx")})
    return {"title": info.get("title") or "Без названия", "thumbnail": info.get("thumbnail"),
            "duration": info.get("duration"), "uploader": info.get("uploader") or info.get("channel"),
            "extractor": info.get("extractor_key"), "resolutions": resolutions, "formats": formats,
            "url": url}


def inspect_media(url, config=None):
    """Inspect exactly one video, even when its URL also contains a playlist."""
    return _media_from_info(_extract_json(url, ["--no-playlist"], config), url)


def _youtube_video_url(video_id):
    return f"https://www.youtube.com/watch?v={video_id}"


def _entry_target(entry, source_url, index):
    for key in ("webpage_url", "url"):
        candidate = entry.get(key)
        if isinstance(candidate, str) and validate_url(candidate):
            return candidate, None
    extractor = str(entry.get("ie_key") or entry.get("extractor_key") or "").lower()
    source_host = (urlparse(source_url).hostname or "").lower()
    if ("youtube" in extractor or source_host == "youtube.com" or source_host.endswith(".youtube.com") or source_host == "youtu.be") and entry.get("id"):
        return _youtube_video_url(entry["id"]), None
    return source_url, index


def inspect_link(url, config=None):
    """Return media formats and, when present, individual playlist entries."""
    parsed = urlparse(url)
    source_host = (parsed.hostname or "").lower()
    is_youtube = source_host in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com")
    query = parse_qs(parsed.query)
    playlist_id = (query.get("list") or [None])[0] if is_youtube else None
    current_id = (query.get("v") or [None])[0] if is_youtube else None
    if source_host == "youtu.be" and parsed.path.strip("/"):
        current_id = parsed.path.strip("/")

    info = None
    try:
        info = _extract_json(url, ["--yes-playlist", "--flat-playlist"], config)
    except RuntimeError:
        if not (playlist_id and current_id):
            raise
    entries = (info.get("entries") or []) if info else []
    if playlist_id and not entries:
        # YouTube Mix links sometimes resolve as one video. Ask the playlist
        # extractor directly before deciding that its entries are unavailable.
        playlist_url = f"https://www.youtube.com/playlist?list={quote(playlist_id, safe='')}"
        try:
            playlist_info = _extract_json(playlist_url, ["--yes-playlist", "--flat-playlist"], config)
            if playlist_info.get("entries"):
                info, entries = playlist_info, playlist_info["entries"]
        except RuntimeError:
            pass
    if not entries:
        if playlist_id and current_id:
            current_url = _youtube_video_url(current_id)
            media = _media_from_info(info, current_url) if info and info.get("formats") else inspect_media(current_url, config)
            media["playlist"] = {"title": "YouTube Mix" if playlist_id.startswith("RD") else "Плейлист",
                                 "count": 0, "items": [],
                                 "current": {"index": None, "id": current_id, "title": media["title"],
                                             "url": current_url, "playlist_item_index": None},
                                 "error": "YouTube не отдал список видео. Можно скачать текущее видео; попробуйте обновить yt-dlp для всего плейлиста."}
            return media
        return {**_media_from_info(info, url), "playlist": None}

    items = []
    for position, entry in enumerate(entries, 1):
        if not entry:
            continue
        try:
            index = int(entry.get("playlist_index") or position)
        except (TypeError, ValueError):
            index = position
        target, playlist_item_index = _entry_target(entry, url, index)
        thumbs = entry.get("thumbnails") or []
        thumbnail = entry.get("thumbnail") or (thumbs[-1].get("url") if thumbs else None)
        if not thumbnail and "youtube.com/watch?v=" in target:
            video_id = parse_qs(urlparse(target).query).get("v", [None])[0]
            if video_id:
                thumbnail = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
        items.append({"index": index, "id": entry.get("id"), "title": entry.get("title") or f"Видео {index}",
                      "url": target, "thumbnail": thumbnail, "playlist_item_index": playlist_item_index})
    if not items:
        raise RuntimeError("В плейлисте нет доступных видео.")

    current = next((item for item in items if item["id"] == current_id), None)
    if current_id and current is None:
        current = {"index": None, "id": current_id, "title": None,
                   "url": _youtube_video_url(current_id), "playlist_item_index": None}
    preview_item = current or items[0]
    if preview_item["playlist_item_index"] is None:
        media = inspect_media(preview_item["url"], config)
    else:
        item_info = _extract_json(url, ["--yes-playlist", "--playlist-items", str(preview_item["playlist_item_index"])], config)
        media = _media_from_info(item_info, preview_item["url"])
    media["playlist"] = {"title": info.get("title") or "Плейлист", "count": len(items),
                         "items": items, "current": current}
    return media


def build_command(url, mode="video_audio", resolution="best", audio_format="mp3", audio_quality="best", config=None, output_dir=None, playlist_item_index=None, resolution_is_cap=False):
    if not validate_url(url):
        raise ValueError("Введите корректную ссылку http или https.")
    if mode not in ("video_audio", "video_only", "audio_only"):
        raise ValueError("Неизвестный режим загрузки.")
    if resolution != "best" and (not isinstance(resolution, int) or resolution < 1 or resolution > 10000):
        raise ValueError("Некорректное разрешение.")
    if audio_format not in ("mp3", "m4a", "opus") or audio_quality not in ("best", "medium", "low"):
        raise ValueError("Некорректный формат аудио.")
    config = config or load_config()
    folder = Path(output_dir or config["download_dir"]).expanduser().resolve()
    work = folder / ".work"
    work.mkdir(parents=True, exist_ok=True)
    args = _base_args(config) + ["--newline", "--progress", "--restrict-filenames", "--no-overwrites",
                                  "--continue", "--part", "--retries", "10", "--fragment-retries", "10",
                                  "--retry-sleep", "http:exp=1:20", "--retry-sleep", "fragment:exp=1:20",
                                  "--socket-timeout", "20",
                                  "-P", f"home:{work}", "-P", f"temp:{work}",
                                  "-o", "%(title).180B [%(id)s].%(ext)s",
                                  "--print", "after_move:FILE:%(filepath)s"]
    if playlist_item_index is None:
        args += ["--no-playlist", "--playlist-items", "1"]
    else:
        if not isinstance(playlist_item_index, int) or playlist_item_index < 1:
            raise ValueError("Некорректный номер видео в плейлисте.")
        args += ["--yes-playlist", "--playlist-items", str(playlist_item_index)]
    if config.get("speed_limit_mbps", 0):
        args += ["--limit-rate", f"{float(config['speed_limit_mbps']):g}M"]
    limit = "" if resolution == "best" else f"[height{'<=' if resolution_is_cap else '='}{resolution}]"
    if mode == "video_audio":
        if not executable("ffmpeg"):
            raise RuntimeError("Для видео со звуком нужен ffmpeg.")
        args += ["-f", f"bv{limit}[ext=mp4]+ba[ext=m4a]/bv{limit}+ba/b{limit}",
                 "--merge-output-format", "mp4"]
    elif mode == "video_only":
        if not executable("ffmpeg"):
            raise RuntimeError("Для удаления аудиодорожки нужен ffmpeg.")
        args += ["-f", f"bv{limit}/b{limit}"]
    else:
        if not executable("ffmpeg"):
            raise RuntimeError("Для конвертации аудио нужен ffmpeg.")
        quality = {"best": "0", "medium": "5", "low": "9"}[audio_quality]
        args += ["-f", "bestaudio/best", "--extract-audio", "--audio-format", audio_format,
                 "--audio-quality", quality, "--add-metadata", "--embed-thumbnail"]
    return args + [url]


def _run_ffmpeg(args, cancel_event, on_process, pause_event=None):
    process = subprocess.Popen([executable("ffmpeg"), "-y", *args], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if on_process:
        on_process(process)
    _, error = process.communicate()
    if pause_event and pause_event.is_set():
        raise PausedDownload("Загрузка приостановлена.")
    if cancel_event.is_set():
        raise InterruptedError("Загрузка отменена.")
    if process.returncode:
        raise RuntimeError("ffmpeg: " + error.decode(errors="replace")[-700:])


def _streams(path):
    probe = shutil.which("ffprobe")
    if probe:
        result = subprocess.run([probe, "-v", "error", "-show_entries", "stream=codec_type", "-of", "json", str(path)],
                                capture_output=True, text=True, timeout=30)
        if result.returncode:
            raise RuntimeError("Не удалось проверить готовый файл: " + result.stderr[-300:])
        return {stream.get("codec_type") for stream in json.loads(result.stdout).get("streams", [])}
    result = subprocess.run([executable("ffmpeg"), "-i", str(path)], capture_output=True, text=True, timeout=30)
    return {kind for kind in ("video", "audio") if re.search(rf"Stream #.*{kind.capitalize()}:", result.stderr)}


def _unique_destination(folder, name):
    path = folder / name
    counter = 2
    while path.exists():
        original = Path(name)
        path = folder / f"{original.stem} ({counter}){original.suffix}"
        counter += 1
    return path


PROGRESS = re.compile(r"\[download\]\s+(?P<percent>\d+(?:\.\d+)?)%\s+of\s+(?P<size>\S+)(?:\s+at\s+(?P<speed>\S+))?(?:\s+ETA\s+(?P<eta>\S+))?")


def _fetch_with_ytdlp(command, cancel_event, on_progress, on_process, pause_event=None):
    if pause_event and pause_event.is_set():
        raise PausedDownload("Загрузка приостановлена.")
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, errors="replace", bufsize=1)
    if on_process:
        on_process(process)
    files, recent = [], []
    try:
        for raw in process.stdout:
            line = raw.strip()
            if line.startswith("FILE:"):
                files.append(line[5:])
            match = PROGRESS.search(line)
            if match and on_progress:
                on_progress({"percent": float(match["percent"]), "size": match["size"],
                             "speed": match["speed"] or "—", "eta": match["eta"] or "—", "status": "downloading"})
            elif ("[Merger]" in line or "[ExtractAudio]" in line or "[VideoRemuxer]" in line) and on_progress:
                on_progress({"status": "processing", "message": "Обработка файла…"})
            if line and not re.match(r"\[download\]\s+\d+(?:\.\d+)?%", line):
                recent.append(line)
                recent = recent[-8:]
            if cancel_event.is_set() or (pause_event and pause_event.is_set()):
                process.terminate()
                break
        code = process.wait()
        if pause_event and pause_event.is_set():
            raise PausedDownload("Загрузка приостановлена.")
        if cancel_event.is_set():
            raise InterruptedError("Загрузка отменена.")
        if code:
            raise RuntimeError("\n".join(recent)[-800:] or "Ошибка yt-dlp.")
        return files
    finally:
        if process.poll() is None:
            process.terminate()
        if on_process:
            on_process(None)


def _youtube_host(url):
    host = (urlparse(url).hostname or "").lower()
    return host in ("youtube.com", "youtu.be") or host.endswith(".youtube.com")


def _alternate_format(mode, resolution, resolution_is_cap):
    limit = "" if resolution == "best" else f"[height{'<=' if resolution_is_cap else '='}{resolution}]"
    if mode == "video_audio":
        return f"bv{limit}[ext=webm]+ba[ext=webm]/bv{limit}+ba/b{limit}"
    if mode == "video_only":
        return f"bv{limit}[ext=webm]/bv{limit}/b{limit}"
    return "ba[ext=webm]/bestaudio/best"


def download(url, mode="video_audio", resolution="best", audio_format="mp3", audio_quality="best",
             config=None, output_dir=None, on_progress=None, cancel_event=None, on_process=None, playlist_item_index=None, resolution_is_cap=False, pause_event=None):
    """Download one URL, report progress, and return the final file paths."""
    command = build_command(url, mode, resolution, audio_format, audio_quality, config, output_dir, playlist_item_index, resolution_is_cap)
    folder = Path(output_dir or (config or load_config())["download_dir"]).expanduser().resolve()
    cancel_event = cancel_event or threading.Event()
    try:
        try:
            files = _fetch_with_ytdlp(command, cancel_event, on_progress, on_process, pause_event)
        except RuntimeError as exc:
            if "403" not in str(exc) or not _youtube_host(url) or cancel_event.is_set():
                raise
            if on_progress:
                on_progress({"status": "starting", "percent": 0, "message": "YouTube отклонил поток. Пробуем другой формат того же качества…"})
            shutil.rmtree(folder / ".work", ignore_errors=True)
            (folder / ".work").mkdir(parents=True, exist_ok=True)
            alternate = command.copy()
            alternate[alternate.index("-f") + 1] = _alternate_format(mode, resolution, resolution_is_cap)
            try:
                files = _fetch_with_ytdlp(alternate, cancel_event, on_progress, on_process, pause_event)
            except RuntimeError as retry_error:
                if "403" in str(retry_error):
                    raise RuntimeError("YouTube отклонил оба доступных потока (HTTP 403). Обновите yt-dlp или выберите другое разрешение. Для некоторых роликов YouTube может требовать дополнительный доступ.") from retry_error
                raise
        existing = [str(Path(path).resolve()) for path in files if Path(path).is_file()]
        if not existing:
            raise RuntimeError("yt-dlp не сообщил путь готового файла.")
        final_files = []
        for file in existing:
            source = Path(file)
            if mode == "video_only":
                if cancel_event.is_set():
                    raise InterruptedError("Загрузка отменена.")
                temp = source.with_name(source.stem + ".silent" + source.suffix)
                if on_progress:
                    on_progress({"status": "processing", "message": "Удаляем аудиодорожку…"})
                _run_ffmpeg(["-i", str(source), "-map", "0:v:0", "-c:v", "copy", "-an", str(temp)], cancel_event, on_process, pause_event)
                os.replace(temp, source)
            elif mode == "video_audio":
                if on_progress:
                    on_progress({"status": "processing", "message": "Проверяем и собираем звук…"})
                if not {"video", "audio"}.issubset(_streams(source)):
                    raise RuntimeError("Скачанный файл не содержит одновременно видео и звук.")
                temp = source.with_name(source.stem + ".verified.mp4")
                try:
                    _run_ffmpeg(["-i", str(source), "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy",
                                 "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(temp)],
                                cancel_event, on_process, pause_event)
                except RuntimeError:
                    temp.unlink(missing_ok=True)
                    if on_progress:
                        on_progress({"status": "processing", "message": "Перекодируем видеопоток для MP4…"})
                    _run_ffmpeg(["-i", str(source), "-map", "0:v:0", "-map", "0:a:0", "-c:v", "libx264",
                                 "-preset", "fast", "-crf", "20", "-c:a", "aac", "-b:a", "192k",
                                 "-movflags", "+faststart", str(temp)], cancel_event, on_process, pause_event)
                source.unlink()
                source = temp
            expected = {"audio"} if mode == "audio_only" else {"video"} if mode == "video_only" else {"video", "audio"}
            streams = _streams(source)
            if not expected.issubset(streams) or (mode == "video_only" and "audio" in streams):
                raise RuntimeError("Готовый файл не содержит ожидаемые видео- и аудиопотоки.")
            destination = _unique_destination(folder, source.name.replace(".verified.mp4", ".mp4"))
            shutil.move(str(source), str(destination))
            final_files.append(str(destination))
        shutil.rmtree(folder / ".work", ignore_errors=True)
        return final_files
    finally:
        if on_process:
            on_process(None)
