"""FastAPI server for the local media downloader."""

import asyncio
import json
import os
import subprocess
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core.config import ROOT, load_config, save_config
from core.browser_cookies import COOKIE_CACHE, cookie_status, discover_browsers, export_browser_cookies
from core.dependencies import install_ffmpeg, install_ytdlp, latest_ytdlp, status
from core.downloader import build_command, inspect_link, is_auth_error
from core.folder_picker import choose_directory
from core.queue import DownloadQueue

@asynccontextmanager
async def lifespan(_app):
    threading.Thread(target=check_update, daemon=True).start()
    yield
    await asyncio.to_thread(queue.shutdown)


app = FastAPI(title="MediaDock", docs_url="/api/docs", redoc_url=None, lifespan=lifespan)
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
    return {"ok": True, "api_version": 5}


@app.post("/api/inspect")
def inspect(request: InspectRequest):
    try:
        return inspect_cached(request.url)
    except (ValueError, RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        raise HTTPException(400, str(exc)) from exc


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
                selected = [{"url": media["url"], "title": media["title"], "index": None,
                             "playlist_item_index": None}]
            if request.mode != "audio_only" and resolution not in media["resolutions"]:
                raise ValueError(f"Качество {resolution}p недоступно для «{media['title']}».")
            for entry in selected:
                items.append({"url": entry["url"], "title": entry.get("title") or media["title"],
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
