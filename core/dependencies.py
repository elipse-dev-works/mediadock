import os
import platform
import shutil
import stat
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

from .config import ROOT

BIN = ROOT / "bin"
_install_lock = threading.Lock()


def executable(name):
    local = BIN / (name + (".exe" if os.name == "nt" else ""))
    if local.is_file():
        return str(local)
    return shutil.which(name)


def version(name):
    path = executable(name)
    if not path:
        return None
    try:
        output = subprocess.run([path, "-version" if name == "ffmpeg" else "--version"], capture_output=True, text=True, timeout=10)
        return output.stdout.splitlines()[0].strip() if output.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def status():
    result = {}
    for name in ("yt-dlp", "ffmpeg"):
        found = version(name)
        result[name] = {"installed": bool(found), "version": found, "path": executable(name)}
    return result


def latest_ytdlp():
    request = urllib.request.Request("https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest", headers={"User-Agent": "MediaDock/1.0"})
    with urllib.request.urlopen(request, timeout=15) as response:
        import json
        return json.load(response)["tag_name"]


def _ytdlp_asset():
    system = platform.system()
    machine = platform.machine().lower()
    if system == "Windows":
        return "yt-dlp_arm64.exe" if machine in ("arm64", "aarch64") else "yt-dlp.exe"
    if system == "Darwin":
        return "yt-dlp_macos"
    if system == "Linux":
        return "yt-dlp_linux_aarch64" if machine in ("aarch64", "arm64") else "yt-dlp_linux" if machine in ("x86_64", "amd64") else "yt-dlp"
    return "yt-dlp"


def install_ytdlp():
    with _install_lock:
        BIN.mkdir(exist_ok=True)
        asset = _ytdlp_asset()
        target = BIN / ("yt-dlp.exe" if os.name == "nt" else "yt-dlp")
        temp = target.with_name("yt-dlp.download.exe" if os.name == "nt" else "yt-dlp.download")
        url = f"https://github.com/yt-dlp/yt-dlp/releases/latest/download/{asset}"
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "MediaDock/1.0"})
            with urllib.request.urlopen(request, timeout=90) as response, temp.open("wb") as output:
                shutil.copyfileobj(response, output)
            temp.chmod(temp.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            check = subprocess.run([str(temp), "--version"], capture_output=True, text=True, timeout=20)
            if check.returncode:
                raise RuntimeError("Скачанный yt-dlp не запускается: " + check.stderr[-300:])
            temp.replace(target)
            return status()["yt-dlp"]
        finally:
            temp.unlink(missing_ok=True)


def install_ffmpeg():
    """Use the platform wheel's bundled binary and copy it into project/bin."""
    with _install_lock:
        import imageio_ffmpeg
        source = Path(imageio_ffmpeg.get_ffmpeg_exe())
        BIN.mkdir(exist_ok=True)
        target = BIN / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
        temp = target.with_name("ffmpeg.download.exe" if os.name == "nt" else "ffmpeg.download")
        try:
            shutil.copy2(source, temp)
            temp.chmod(temp.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            check = subprocess.run([str(temp), "-version"], capture_output=True, text=True, timeout=20)
            if check.returncode:
                raise RuntimeError("Скачанный ffmpeg не запускается.")
            temp.replace(target)
            return status()["ffmpeg"]
        finally:
            temp.unlink(missing_ok=True)
