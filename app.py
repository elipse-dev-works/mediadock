"""FastAPI server for the local media downloader."""

import asyncio
import json
import mimetypes
import os
import subprocess
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core.config import ROOT, load_config, save_config
from core.browser_cookies import COOKIE_CACHE, cookie_status, discover_browsers, export_browser_cookies
from core.dependencies import install_ffmpeg, install_ytdlp, latest_ytdlp, status
from core.downloader import build_command, inspect_link, is_auth_error, validate_url
from core.extension_cookies import create_cookie_file
from core.folder_picker import choose_directory
from core.media_library import audio_metadata, embedded_cover
from core.queue import DownloadQueue

@asynccontextmanager
async def lifespan(_app):
    threading.Thread(target=check_update, daemon=True).start()
    yield
    await asyncio.to_thread(queue.shutdown)


app = FastAPI(title="MediaDock", docs_url="/api/docs", redoc_url=None, lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origin_regex=r"^(chrome-extension|moz-extension)://[a-zA-Z0-9-]+$",
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type"])
queue = DownloadQueue()
latest_cache = {"version": None, "error": None}
inspection_cache = {}
inspection_lock = threading.Lock()


def inspect_cached(url):
    url = url.strip()
    with inspection_lock:
        cached = inspection_cache.get(url)
        if cached and time.monotonic() - cached[0] < 300:
            return cached[1]
    try:
        media = inspect_link(url)
    except Exception as exc:
        if is_auth_error(exc) and cookie_status()["mode"] == "browser_cache":
            save_config({"cookies_auth_warning": True})
        raise
    with inspection_lock:
        inspection_cache[url] = (time.monotonic(), media)
    return media


class InspectRequest(BaseModel):
    url: str


class PageCookie(BaseModel):
    name: str = Field(min_length=1, max_length=256)
    value: str = Field(max_length=8192)
    domain: str = Field(min_length=1, max_length=255)
    path: str = "/"
    secure: bool = False
    http_only: bool = False
    expiration_date: float | None = None


class ExtensionInfoRequest(BaseModel):
    url: str = Field(max_length=4096)
    cookies: list[PageCookie] = Field(default_factory=list, max_length=500)


class ExtensionDownloadRequest(ExtensionInfoRequest):
    mode: str = "video_audio"
    resolution: int | None = None
    audio_format: str = "mp3"
    audio_quality: str = "best"


class QueueRequest(BaseModel):
    urls: list[str] = Field(min_length=1, max_length=50)
    mode: str = "video_audio"
    resolution: int | None = None
    audio_format: str = "mp3"
    audio_quality: str = "best"
    playlist_mode: str = "current"
    first_count: int = Field(default=1, ge=1)


class SettingsRequest(BaseModel):
    download_dir: str
    speed_limit_mbps: float = 0
    concurrent_downloads: int = 3


class BrowserCookieRequest(BaseModel):
    browser: str
    profile: str | None = None
    mode: str = "browser_cache"


@app.get("/api/health")
def health():
    return {"ok": True, "api_version": 6}


@app.post("/api/inspect")
def inspect(request: InspectRequest):
    try:
        return inspect_cached(request.url)
    except (ValueError, RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        raise HTTPException(400, str(exc)) from exc


def _extension_inspection(url: str, cookies: list[PageCookie], cookie_file=None):
    if not validate_url(url):
        raise ValueError("Enter a valid media URL.")
    if not cookies:
        return inspect_cached(url)
    config = {**load_config(), "cookies_mode": "manual", "cookies_file": str(cookie_file)}
    return inspect_link(url, config=config)


@app.post("/api/info")
def extension_info(request: ExtensionInfoRequest):
    cookie_file = None
    try:
        cookie_file = create_cookie_file(request.url, [cookie.model_dump() for cookie in request.cookies])
        media = _extension_inspection(request.url, request.cookies, cookie_file)
        formats = media.get("formats") or []
        video = any(fmt.get("vcodec") not in (None, "none") for fmt in formats)
        audio = any(fmt.get("acodec") not in (None, "none") for fmt in formats)
        playlist = media.get("playlist")
        return {"status": "ready", "title": media["title"], "thumbnail": media.get("thumbnail"),
                "duration": media.get("duration"), "resolutions": media.get("resolutions") or [],
                "modes": {"video_audio": video and audio, "video_only": video, "audio_only": audio},
                "playlist": {"title": playlist["title"], "count": playlist["count"],
                             "current_available": bool(playlist.get("current"))} if playlist else None}
    except (ValueError, RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        raise HTTPException(400, str(exc)) from exc
    finally:
        if cookie_file:
            cookie_file.unlink(missing_ok=True)


@app.post("/api/download")
def extension_download(request: ExtensionDownloadRequest):
    cookie_file = None
    submitted = False
    try:
        cookie_file = create_cookie_file(request.url, [cookie.model_dump() for cookie in request.cookies])
        media = _extension_inspection(request.url, request.cookies, cookie_file)
        playlist = media.get("playlist")
        if playlist:
            current = playlist.get("current")
            if not current:
                raise ValueError("Open MediaDock WebUI to choose items from this playlist.")
            target = current["url"]
            title = current.get("title") or media["title"]
            thumbnail = current.get("thumbnail") or media.get("thumbnail")
        else:
            target, title, thumbnail = media["url"], media["title"], media.get("thumbnail")
        if request.mode != "audio_only" and request.resolution not in media["resolutions"]:
            raise ValueError("Choose an available resolution after checking formats.")
        resolution = request.resolution if request.resolution is not None else "best"
        config = {**load_config(), "cookies_mode": "manual", "cookies_file": str(cookie_file)} if cookie_file else None
        build_command(target, request.mode, resolution, request.audio_format, request.audio_quality, config=config)
        item = {"url": target, "title": title, "thumbnail": thumbnail, "uploader": media.get("uploader"),
                "mode": request.mode, "resolution": resolution, "audio_format": request.audio_format,
                "audio_quality": request.audio_quality, "extension_cookie_file": str(cookie_file) if cookie_file else None}
        job = queue.submit_items([item])[0]
        submitted = True
        return {"status": job["status"], "jobs": [{"id": job["id"], "title": job["title"],
                                                   "status": job["status"], "percent": job["percent"]}]}
    except (ValueError, RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        raise HTTPException(400, str(exc)) from exc
    finally:
        if cookie_file and not submitted:
            cookie_file.unlink(missing_ok=True)


@app.get("/api/download/{job_id}")
def extension_progress(job_id: str):
    job = queue.public(job_id)
    if not job:
        raise HTTPException(404, "Download not found.")
    return {key: job.get(key) for key in ("id", "title", "status", "percent", "speed", "size", "eta")}


@app.post("/api/jobs")
def add_jobs(request: QueueRequest):
    try:
        if request.playlist_mode not in ("current", "first", "all"):
            raise ValueError("Выберите, какую часть плейлиста скачать.")
        if request.mode != "audio_only" and request.resolution is None:
            raise ValueError("Сначала получите и выберите доступное качество видео.")
        resolution = request.resolution if request.resolution is not None else "best"
        build_command(request.urls[0], request.mode, resolution, request.audio_format, request.audio_quality)
        items = []
        for url in request.urls:
            media = inspect_cached(url)
            playlist = media.get("playlist")
            if playlist:
                if request.playlist_mode == "current":
                    if not playlist["current"]:
                        raise ValueError("В ссылке нет отдельного текущего видео. Выберите первые видео или весь плейлист.")
                    selected = [playlist["current"]]
                elif request.playlist_mode == "first":
                    selected = playlist["items"][:request.first_count]
                else:
                    selected = playlist["items"]
                if not selected:
                    raise ValueError(playlist.get("error") or "Не удалось получить список видео плейлиста.")
            else:
                selected = [{"url": media["url"], "title": media["title"], "thumbnail": media.get("thumbnail"), "index": None,
                             "playlist_item_index": None}]
            if request.mode != "audio_only" and resolution not in media["resolutions"]:
                raise ValueError(f"Качество {resolution}p недоступно для «{media['title']}».")
            for entry in selected:
                items.append({"url": entry["url"], "title": entry.get("title") or media["title"],
                              "thumbnail": entry.get("thumbnail") or (media.get("thumbnail") if entry["url"] == media["url"] else None),
                              "uploader": media.get("uploader") if entry["url"] == media["url"] else None,
                              "playlist_title": playlist["title"] if playlist else None,
                              "playlist_index": entry.get("index"), "playlist_item_index": entry.get("playlist_item_index"),
                              "resolution_is_cap": bool(playlist and request.playlist_mode != "current"),
                              "mode": request.mode, "resolution": resolution,
                              "audio_format": request.audio_format, "audio_quality": request.audio_quality})
        return queue.submit_items(items)
    except (ValueError, RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/api/jobs")
def list_jobs():
    return queue.all()


@app.get("/api/storage")
def get_storage():
    return queue.storage()


@app.delete("/api/jobs/finished/files")
def clear_finished_files():
    return queue.clear_finished()


@app.delete("/api/jobs/{job_id}/files")
def delete_job_files(job_id: str):
    try:
        result = queue.delete_files(job_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if result is None:
        raise HTTPException(404, "Готовая загрузка не найдена.")
    return result


@app.get("/api/jobs/events")
async def job_events():
    async def stream():
        while True:
            yield "data: " + json.dumps(queue.all(), ensure_ascii=False) + "\n\n"
            await asyncio.sleep(0.6)
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job = queue.public(job_id)
    if not job:
        raise HTTPException(404, "Загрузка не найдена.")
    return job


@app.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str):
    job = queue.cancel(job_id)
    if not job:
        raise HTTPException(404, "Загрузка не найдена.")
    return job


@app.post("/api/jobs/{job_id}/pause")
def pause_job(job_id: str):
    job = queue.pause(job_id)
    if not job:
        raise HTTPException(404, "Загрузка не найдена.")
    return job


@app.post("/api/jobs/{job_id}/resume")
def resume_job(job_id: str):
    job = queue.resume(job_id)
    if not job:
        raise HTTPException(404, "Загрузка не найдена.")
    return job


def _job_file(job_id, index):
    job = queue.public(job_id)
    if not job or job["status"] != "done" or index < 0 or index >= len(job["files"]):
        raise HTTPException(404, "Файл не найден.")
    path = Path(job["files"][index])
    if not path.is_file():
        raise HTTPException(404, "Файл больше не существует.")
    return path


@app.get("/api/jobs/{job_id}/files/{index}")
def get_file(job_id: str, index: int):
    path = _job_file(job_id, index)
    return FileResponse(path, filename=path.name)


@app.get("/api/jobs/{job_id}/files/{index}/view")
def view_file(job_id: str, index: int):
    path = _job_file(job_id, index)
    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if not media_type.startswith(("video/", "audio/")):
        raise HTTPException(415, "Просмотр этого формата недоступен.")
    return FileResponse(path, media_type=media_type, content_disposition_type="inline")


@app.get("/api/jobs/{job_id}/files/{index}/metadata")
def file_metadata(job_id: str, index: int):
    path = _job_file(job_id, index)
    try:
        return audio_metadata(path)
    except Exception:
        return {"title": "", "artist": "", "album": "", "duration": None, "has_cover": False}


@app.get("/api/jobs/{job_id}/files/{index}/cover")
def file_cover(job_id: str, index: int):
    path = _job_file(job_id, index)
    try:
        cover = embedded_cover(path)
    except Exception:
        cover = None
    if not cover:
        raise HTTPException(404, "Обложка не найдена.")
    data, media_type = cover
    return Response(content=data, media_type=media_type, headers={"Cache-Control": "private, max-age=3600"})


@app.post("/api/jobs/{job_id}/open-folder")
def open_folder(job_id: str):
    path = _job_file(job_id, 0).parent
    try:
        if sys.platform == "win32":
            os.startfile(str(path))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as exc:
        raise HTTPException(500, f"Не удалось открыть папку: {exc}") from exc
    return {"ok": True}


@app.get("/api/settings")
def get_settings():
    return load_config()


@app.get("/api/settings/browsers")
def get_browsers():
    return {"browsers": discover_browsers(), "cookies": cookie_status()}


@app.post("/api/settings/browser-cookies")
def import_browser_cookies(request: BrowserCookieRequest):
    candidates = discover_browsers()
    selected = next((item for item in candidates if item["browser"] == request.browser and
                     (not request.profile or item["profile"] == request.profile)), None)
    if not selected:
        raise HTTPException(400, "Профиль браузера не найден. Обновите список браузеров.")
    if request.mode == "browser_live":
        if sys.platform == "win32":
            raise HTTPException(400, "На Windows используйте экспорт cookies в файл.")
        save_config({"cookies_mode": "browser_live", "cookies_browser": request.browser,
                     "cookies_profile": selected["profile"], "cookies_auth_warning": False})
        return cookie_status()
    if request.mode != "browser_cache":
        raise HTTPException(400, "Неизвестный режим cookies.")
    try:
        result = export_browser_cookies(request.browser, selected["profile"])
        with inspection_lock:
            inspection_cache.clear()
        return result
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(409 if str(exc).startswith("Закройте ") else 400, str(exc)) from exc


@app.put("/api/settings")
def put_settings(request: SettingsRequest):
    try:
        return save_config(request.model_dump())
    except (OSError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/settings/select-directory")
def select_directory():
    try:
        return {"path": choose_directory()}
    except RuntimeError as exc:
        raise HTTPException(500, str(exc)) from exc


@app.post("/api/settings/cookies")
async def upload_cookies(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".txt"):
        raise HTTPException(400, "Нужен файл cookies.txt.")
    content = await file.read(2_000_001)
    if len(content) > 2_000_000:
        raise HTTPException(400, "Файл cookies слишком большой (максимум 2 МБ).")
    folder = ROOT / "private"
    folder.mkdir(exist_ok=True)
    path = folder / "cookies.txt"
    path.write_bytes(content)
    if os.name != "nt":
        path.chmod(0o600)
    save_config({"cookies_file": str(path), "cookies_mode": "manual", "cookies_auth_warning": False})
    with inspection_lock:
        inspection_cache.clear()
    return {"ok": True, "name": "cookies.txt"}


@app.delete("/api/settings/cookies")
def delete_cookies():
    old = load_config()["cookies_file"]
    save_config({"cookies_file": "", "cookies_mode": "none", "cookies_browser": "", "cookies_profile": "",
                 "cookies_updated_at": None, "cookies_auth_warning": False})
    if old and Path(old).parent == ROOT / "private":
        Path(old).unlink(missing_ok=True)
    if old == str(COOKIE_CACHE):
        COOKIE_CACHE.unlink(missing_ok=True)
    with inspection_lock:
        inspection_cache.clear()
    return {"ok": True}


@app.get("/api/dependencies")
def dependencies():
    return {"dependencies": status(), "latest": latest_cache}


@app.post("/api/dependencies/check-update")
def check_update():
    try:
        latest_cache.update(version=latest_ytdlp(), error=None)
    except Exception as exc:
        latest_cache.update(error=str(exc))
    return {"dependencies": status(), "latest": latest_cache}


@app.post("/api/dependencies/{name}/install")
def install_dependency(name: str):
    if name not in ("yt-dlp", "ffmpeg"):
        raise HTTPException(404, "Неизвестная зависимость.")
    with queue.lock:
        if queue.active:
            raise HTTPException(409, "Дождитесь завершения активных загрузок перед обновлением.")
    try:
        result = install_ytdlp() if name == "yt-dlp" else install_ffmpeg()
        with inspection_lock:
            inspection_cache.clear()
        return result
    except Exception as exc:
        raise HTTPException(500, str(exc)) from exc


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
