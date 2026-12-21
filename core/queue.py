"""Persistent parallel download queue with pause, resume, and network retries."""

import json
import os
import shutil
import threading
import time
import uuid
from collections import deque
from pathlib import Path

from .browser_cookies import cookie_status
from .config import DATA_DIR, load_config, save_config
from .downloader import PausedDownload, download, is_auth_error, is_transient_error, validate_url


class DownloadQueue:
    def __init__(self, state_file=None):
        self.jobs = {}
        self.waiting = deque()
        self.active = 0
        self.lock = threading.RLock()
        self.condition = threading.Condition(self.lock)
        self.state_file = Path(state_file) if state_file else DATA_DIR / "jobs.json"
        self._last_save = 0
        self.stopping = False
        self._load_state()
        threading.Thread(target=self._dispatch, daemon=True).start()

    def _load_state(self):
        try:
            saved = json.loads(self.state_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(saved, list):
            return
        for item in saved:
            if not isinstance(item, dict) or not validate_url(item.get("url")) or not item.get("id"):
                continue
            job = {**item, "cancel_event": threading.Event(), "pause_event": threading.Event(), "process": None}
            if job.get("status") in ("starting", "downloading", "processing", "retrying", "queued", "pausing"):
                job.update(status="queued", message="Восстановлено после перезапуска")
                self.waiting.append(job["id"])
            elif job.get("status") == "paused":
                job["pause_event"].set()
            self.jobs[job["id"]] = job

    def _save_state(self, force=False):
        with self.lock:
            now = time.monotonic()
            if not force and now - self._last_save < 2:
                return
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            if os.name != "nt":
                self.state_file.parent.chmod(0o700)
            payload = [{key: value for key, value in job.items()
                        if key not in ("cancel_event", "pause_event", "process")}
                       for job in self.jobs.values()]
            temp = self.state_file.with_suffix(".tmp")
            temp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            if os.name != "nt":
                temp.chmod(0o600)
            temp.replace(self.state_file)
            self._last_save = now

    def submit(self, urls, mode="video_audio", resolution="best", audio_format="mp3", audio_quality="best"):
        if not urls or len(urls) > 50 or any(not validate_url(url) for url in urls):
            raise ValueError("Добавьте от 1 до 50 корректных ссылок http/https.")
        return self.submit_items([{"url": url, "mode": mode, "resolution": resolution,
                                   "audio_format": audio_format, "audio_quality": audio_quality} for url in urls])

    def submit_items(self, items):
        if not items or len(items) > 10000 or any(not validate_url(item.get("url")) for item in items):
            raise ValueError("Очередь может содержать от 1 до 10000 видео с корректными ссылками.")
        result = []
        with self.condition:
            for item in items:
                job_id = uuid.uuid4().hex
                self.jobs[job_id] = {"id": job_id, "url": item["url"], "title": item.get("title"), "thumbnail": item.get("thumbnail"), "uploader": item.get("uploader"),
                                     "output_dir": str(Path(load_config()["download_dir"]) / job_id),
                                     "playlist_title": item.get("playlist_title"), "playlist_index": item.get("playlist_index"),
                                     "playlist_item_index": item.get("playlist_item_index"),
                                     "resolution_is_cap": item.get("resolution_is_cap", False),
                                     "mode": item.get("mode", "video_audio"), "resolution": item.get("resolution", "best"),
                                     "audio_format": item.get("audio_format", "mp3"), "audio_quality": item.get("audio_quality", "best"),
                                     "extension_cookie_file": item.get("extension_cookie_file"),
                                     "status": "queued", "percent": 0, "speed": "—", "size": "—", "eta": "—",
                                     "message": "В очереди", "files": [], "created_at": time.time(), "attempts": 0,
                                     "cancel_event": threading.Event(), "pause_event": threading.Event(), "process": None}
                self.waiting.append(job_id)
                result.append(self.public(job_id))
            self._save_state(force=True)
            self.condition.notify_all()
        return result

    def public(self, job_id):
        with self.lock:
            job = self.jobs.get(job_id)
            if not job:
                return None
            return {key: value for key, value in job.items() if key not in ("cancel_event", "pause_event", "process", "extension_cookie_file")}

    def all(self):
        with self.lock:
            return [self.public(key) for key in reversed(self.jobs)]

    def storage(self):
        """Count only finished files still managed by this queue."""
        with self.lock:
            items = []
            total = 0
            for job in self.jobs.values():
                if job.get("status") != "done" or job.get("deleted_at"):
                    continue
                size = 0
                for name in job.get("files", []):
                    path = Path(name)
                    try:
                        if path.is_file() and not path.is_symlink():
                            size += path.stat().st_size
                    except OSError:
                        continue
                if size:
                    items.append({"id": job["id"], "size": size})
                    total += size
            return {"bytes": total, "warning": total > 5 * 1024 ** 3, "items": items}

    def delete_files(self, job_id):
        """Delete a finished job's files, retaining its history entry."""
        with self.lock:
            job = self.jobs.get(job_id)
            if not job or job.get("status") != "done":
                return None
            folder = Path(job["output_dir"]).resolve()
            files = [Path(name) for name in job.get("files", [])]
            if any(path.is_symlink() or path.resolve().parent != folder for path in files):
                raise ValueError("Файл находится вне папки загрузки.")
            for path in files:
                path.unlink(missing_ok=True)
            job.update(files=[], deleted_at=time.time())
            self._save_state(force=True)
            try:
                folder.rmdir()
            except OSError:
                pass
            return self.public(job_id)

    def clear_finished(self):
        with self.lock:
            ids = [job["id"] for job in self.jobs.values() if job.get("status") == "done" and job.get("files")]
            for job_id in ids:
                self.delete_files(job_id)
            return {"deleted": len(ids), **self.storage()}

    def cancel(self, job_id):
        with self.condition:
            job = self.jobs.get(job_id)
            if not job:
                return None
            if job["status"] in ("done", "cancelled"):
                return self.public(job_id)
            job["cancel_event"].set()
            if job["status"] == "retrying":
                job["pause_event"].set()  # Wake the retry wait immediately.
            else:
                job["pause_event"].clear()
            if job["status"] in ("queued", "paused", "error"):
                job.update(status="cancelled", message="Отменено")
                shutil.rmtree(Path(job.get("output_dir") or Path(load_config()["download_dir"]) / job_id), ignore_errors=True)
                if job.get("extension_cookie_file"):
                    Path(job["extension_cookie_file"]).unlink(missing_ok=True)
            elif job["process"] and job["process"].poll() is None:
                job["process"].terminate()
            self._save_state(force=True)
            self.condition.notify_all()
            return self.public(job_id)

    def pause(self, job_id):
        with self.condition:
            job = self.jobs.get(job_id)
            if not job:
                return None
            if job["status"] in ("done", "error", "cancelled", "paused"):
                return self.public(job_id)
            job["pause_event"].set()
            if job["status"] == "queued":
                job.update(status="paused", message="Приостановлено")
            else:
                job.update(status="pausing", message="Приостанавливаем…")
                if job["process"] and job["process"].poll() is None:
                    job["process"].terminate()
            self._save_state(force=True)
            self.condition.notify_all()
            return self.public(job_id)

    def resume(self, job_id):
        with self.condition:
            job = self.jobs.get(job_id)
            if not job:
                return None
            if job["status"] not in ("paused", "error"):
                return self.public(job_id)
            job["cancel_event"].clear()
            job["pause_event"].clear()
            job.update(status="queued", message="Продолжаем загрузку…")
            self.waiting.append(job_id)
            self._save_state(force=True)
            self.condition.notify_all()
            return self.public(job_id)

    def _dispatch(self):
        while True:
            with self.condition:
                if self.stopping:
                    return
                limit = load_config()["concurrent_downloads"]
                if not self.waiting or self.active >= limit:
                    self.condition.wait(timeout=1)
                    continue
                job_id = self.waiting.popleft()
                job = self.jobs[job_id]
                if job["status"] != "queued":
                    continue
                self.active += 1
                job.update(status="starting", message="Подключение…")
                self._save_state(force=True)
            threading.Thread(target=self._run, args=(job_id,), daemon=True).start()

    def _run(self, job_id):
        with self.lock:
            job = self.jobs[job_id]
            args = {key: job[key] for key in ("url", "mode", "resolution", "audio_format", "audio_quality", "playlist_item_index", "resolution_is_cap")}
            extension_cookie_file = job.get("extension_cookie_file")
            cancel_event = job["cancel_event"]
            pause_event = job["pause_event"]

        def progress(data):
            with self.lock:
                job.update(data)
                if data.get("status") == "downloading":
                    job["message"] = "Скачивание…"
                self._save_state()

        def process(value):
            with self.lock:
                job["process"] = value

        output_dir = Path(job.get("output_dir") or Path(load_config()["download_dir"]) / job_id)
        try:
            if extension_cookie_file:
                if not Path(extension_cookie_file).is_file():
                    raise RuntimeError("Extension page cookies are no longer available.")
                args["config"] = {**load_config(), "cookies_mode": "manual", "cookies_file": extension_cookie_file}
            while True:
                if cancel_event.is_set():
                    raise InterruptedError("Загрузка отменена.")
                if pause_event.is_set():
                    raise PausedDownload("Загрузка приостановлена.")
                try:
                    files = download(**args, output_dir=output_dir, on_progress=progress,
                                     cancel_event=cancel_event, pause_event=pause_event, on_process=process)
                    with self.lock:
                        job.update(status="done", percent=100, files=files, message="Готово", eta="0")
                        self._save_state(force=True)
                    break
                except PausedDownload:
                    raise
                except InterruptedError:
                    raise
                except Exception as exc:
                    if cancel_event.is_set() or pause_event.is_set():
                        raise
                    if is_auth_error(exc) and cookie_status()["mode"] == "browser_cache":
                        save_config({"cookies_auth_warning": True})
                    if not is_transient_error(exc):
                        raise
                    with self.lock:
                        job["attempts"] = job.get("attempts", 0) + 1
                        delay = min(120, 2 ** min(job["attempts"], 7))
                        job.update(status="retrying", message=f"Сеть недоступна. Попытка {job['attempts']} через {delay} с…")
                        self._save_state(force=True)
                    if pause_event.wait(delay):
                        if cancel_event.is_set():
                            raise InterruptedError("Загрузка отменена.")
                        raise PausedDownload("Загрузка приостановлена.")
                    with self.lock:
                        job.update(status="starting", message="Повторное подключение…")
                        self._save_state(force=True)
        except PausedDownload:
            with self.lock:
                job.update(status="paused", message="Приостановлено")
                self._save_state(force=True)
        except InterruptedError:
            with self.lock:
                job.update(status="cancelled", message="Отменено")
                self._save_state(force=True)
        except Exception as exc:
            with self.lock:
                job.update(status="cancelled" if cancel_event.is_set() else "error", message=str(exc)[-1000:])
                self._save_state(force=True)
        finally:
            with self.lock:
                finished = job["status"]
            if finished == "cancelled":
                shutil.rmtree(output_dir, ignore_errors=True)
            elif finished == "done":
                shutil.rmtree(output_dir / ".work", ignore_errors=True)
            if extension_cookie_file and finished in ("done", "cancelled"):
                Path(extension_cookie_file).unlink(missing_ok=True)
            with self.condition:
                self.active -= 1
                self._save_state(force=True)
                self.condition.notify_all()

    def shutdown(self):
        """Stop active child processes and queue their jobs for the next launch."""
        with self.condition:
            self.stopping = True
            active_ids = []
            for job in self.jobs.values():
                if job["status"] in ("starting", "downloading", "processing", "retrying", "pausing"):
                    active_ids.append(job["id"])
                    job["pause_event"].set()
                    process = job.get("process")
                    if process and process.poll() is None:
                        process.terminate()
            self.condition.notify_all()
            deadline = time.monotonic() + 5
            while self.active and time.monotonic() < deadline:
                self.condition.wait(timeout=0.1)
            for job_id in active_ids:
                job = self.jobs[job_id]
                if job["status"] not in ("done", "cancelled"):
                    job.update(status="queued", message="Восстановлено после перезапуска")
                    job["pause_event"].clear()
            self._save_state(force=True)
