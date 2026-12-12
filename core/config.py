import json
import os
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG_FILE = Path(os.environ.get("MEDIADOCK_CONFIG_FILE", ROOT / "config.json"))
DATA_DIR = Path(os.environ.get("MEDIADOCK_DATA_DIR", ROOT / "data"))
DEFAULTS = {"download_dir": str(Path(os.environ.get("MEDIADOCK_DOWNLOAD_DIR", ROOT / "downloads"))),
            "speed_limit_mbps": 0, "concurrent_downloads": 3,
            "cookies_file": "", "cookies_mode": "none", "cookies_browser": "", "cookies_profile": "",
            "cookies_updated_at": None, "cookies_auth_warning": False}
_lock = threading.RLock()


def load_config():
    with _lock:
        if not CONFIG_FILE.exists():
            CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
            CONFIG_FILE.write_text(json.dumps(DEFAULTS, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            saved = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        result = {**DEFAULTS, **{key: saved[key] for key in DEFAULTS if key in saved}}
        folder = Path(result["download_dir"]).expanduser()
        result["download_dir"] = str((folder if folder.is_absolute() else ROOT / folder).resolve())
        if result["cookies_file"]:
            cookies = Path(result["cookies_file"]).expanduser()
            result["cookies_file"] = str((cookies if cookies.is_absolute() else ROOT / cookies).resolve())
        return result


def save_config(values):
    with _lock:
        result = {**load_config(), **values}
        folder = Path(result["download_dir"]).expanduser()
        folder = (folder if folder.is_absolute() else ROOT / folder).resolve()
        folder.mkdir(parents=True, exist_ok=True)
        result["download_dir"] = str(folder)
        result["speed_limit_mbps"] = float(result["speed_limit_mbps"])
        result["concurrent_downloads"] = int(result["concurrent_downloads"])
        if not 0 <= result["speed_limit_mbps"] <= 10000:
            raise ValueError("Лимит скорости должен быть от 0 до 10000 МБ/с.")
        if not 1 <= result["concurrent_downloads"] <= 16:
            raise ValueError("Количество загрузок должно быть от 1 до 16.")
        if result["cookies_file"]:
            cookies = Path(result["cookies_file"]).expanduser()
            cookies = (cookies if cookies.is_absolute() else ROOT / cookies).resolve()
            if not cookies.is_file():
                raise ValueError("Файл cookies не найден.")
            result["cookies_file"] = str(cookies)
        if result["cookies_mode"] not in ("none", "manual", "browser_cache", "browser_live"):
            raise ValueError("Неизвестный режим cookies.")
        if result["cookies_mode"] == "browser_live" and not result["cookies_browser"]:
            raise ValueError("Сначала выберите браузер.")
        temp = CONFIG_FILE.with_suffix(".tmp")
        temp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(CONFIG_FILE)
        return result
