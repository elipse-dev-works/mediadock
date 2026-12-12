"""Discover browser profiles and export cookies with yt-dlp without network access."""

import os
import platform
import time
from pathlib import Path

from .config import DATA_DIR, load_config, save_config

COOKIE_CACHE = DATA_DIR / "cookies.txt"
BROWSER_NAMES = {"chrome": "Chrome", "edge": "Edge", "brave": "Brave", "opera": "Opera", "firefox": "Firefox"}


def _profile_roots(system=None, home=None, env=None):
    system = system or platform.system()
    home = Path(home or Path.home())
    env = os.environ if env is None else env
    if system == "Windows":
        local = Path(env.get("LOCALAPPDATA", home / "AppData/Local"))
        roaming = Path(env.get("APPDATA", home / "AppData/Roaming"))
        return {"chrome": [local / "Google/Chrome/User Data"],
                "edge": [local / "Microsoft/Edge/User Data"],
                "brave": [local / "BraveSoftware/Brave-Browser/User Data"],
                "opera": [roaming / "Opera Software/Opera Stable", roaming / "Opera Software/Opera GX Stable"],
                "firefox": [roaming / "Mozilla/Firefox/Profiles"]}
    if system == "Darwin":
        base = home / "Library/Application Support"
        return {"chrome": [base / "Google/Chrome"], "edge": [base / "Microsoft Edge"],
                "brave": [base / "BraveSoftware/Brave-Browser"],
                "opera": [base / "com.operasoftware.Opera"],
                "firefox": [base / "Firefox/Profiles"]}
    base = home / ".config"
    return {"chrome": [base / "google-chrome", base / "google-chrome-beta"],
            "edge": [base / "microsoft-edge", base / "microsoft-edge-beta"],
            "brave": [base / "BraveSoftware/Brave-Browser"],
            "opera": [base / "opera", base / "opera-beta"],
            "firefox": [home / ".mozilla/firefox", home / ".var/app/org.mozilla.firefox/.mozilla/firefox",
                        home / "snap/firefox/common/.mozilla/firefox"]}


def discover_browsers(system=None, home=None, env=None):
    roots = _profile_roots(system, home, env)
    found = []
    for browser, locations in roots.items():
        best = None
        for base in locations:
            patterns = ("*/cookies.sqlite",) if browser == "firefox" else (
                "Cookies", "Network/Cookies", "*/Cookies", "*/Network/Cookies")
            for pattern in patterns:
                for cookie_db in base.glob(pattern):
                    try:
                        modified = cookie_db.stat().st_mtime
                    except OSError:
                        continue
                    try:
                        modified = max(modified, Path(str(cookie_db) + "-wal").stat().st_mtime)
                    except OSError:
                        pass
                    profile = cookie_db.parent.parent if cookie_db.parent.name == "Network" else cookie_db.parent
                    candidate = {"browser": browser, "name": BROWSER_NAMES[browser],
                                 "profile": str(profile), "modified_at": modified}
                    if best is None or modified > best["modified_at"]:
                        best = candidate
        if best:
            found.append(best)
    return sorted(found, key=lambda item: item["modified_at"], reverse=True)


def cookie_status(config=None):
    config = config or load_config()
    updated = config.get("cookies_updated_at")
    return {"mode": config.get("cookies_mode", "none"), "browser": config.get("cookies_browser", ""),
            "updated_at": updated, "stale": bool(config.get("cookies_mode") == "browser_cache" and
                                                 updated and time.time() - updated > 48 * 3600),
            "auth_warning": bool(config.get("cookies_auth_warning")),
            "cached": COOKIE_CACHE.is_file(), "platform": platform.system()}


def export_browser_cookies(browser, profile=None):
    candidates = discover_browsers()
    selected = next((item for item in candidates if item["browser"] == browser and
                     (profile is None or item["profile"] == profile)), None)
    if not selected:
        raise ValueError("Профиль браузера не найден. Обновите список браузеров.")
    try:
        import yt_dlp
    except ImportError as exc:
        raise RuntimeError("Для экспорта cookies нужен установленный yt-dlp.") from exc
    COOKIE_CACHE.parent.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        COOKIE_CACHE.parent.chmod(0o700)
    temp = COOKIE_CACHE.with_suffix(".tmp")
    temp.unlink(missing_ok=True)
    try:
        # yt-dlp merges cookiesfrombrowser into cookiefile on close. This loads
        # the browser jar locally; no media URL or network request is needed.
        with yt_dlp.YoutubeDL({"cookiesfrombrowser": (browser, selected["profile"], None, None),
                               "cookiefile": str(temp), "quiet": True, "no_warnings": True}) as ydl:
            count = len(ydl.cookiejar)
        if not count or not temp.is_file():
            raise RuntimeError("В профиле браузера не найдены доступные cookies.")
        if os.name != "nt":
            temp.chmod(0o600)
        temp.replace(COOKIE_CACHE)
        save_config({"cookies_file": str(COOKIE_CACHE), "cookies_mode": "browser_cache",
                     "cookies_browser": browser, "cookies_profile": selected["profile"],
                     "cookies_updated_at": time.time(), "cookies_auth_warning": False})
        return cookie_status()
    except Exception as exc:
        temp.unlink(missing_ok=True)
        detail = " ".join(str(item).lower() for item in (exc, exc.__cause__, exc.__context__) if item)
        if platform.system() == "Windows" and any(word in detail for word in
                                                    ("locked", "permission", "access is denied", "database is locked",
                                                     "could not copy", "used by another process", "winerror 32", "sharing violation")):
            raise RuntimeError(f"Закройте {selected['name']} на пару секунд и нажмите «Повторить». После сохранения файла браузер можно снова открыть.") from exc
        if isinstance(exc, (ValueError, RuntimeError)):
            raise
        raise RuntimeError("Не удалось импортировать cookies из браузера. Проверьте доступ к профилю и повторите.") from exc
