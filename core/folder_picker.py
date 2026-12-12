"""Open a native directory picker for the local web application."""

import shutil
import subprocess
import sys
from pathlib import Path

from .config import load_config


def choose_directory():
    initial = Path(load_config()["download_dir"]).expanduser()
    if not initial.is_dir():
        initial = initial.parent if initial.parent.is_dir() else Path.home()

    if sys.platform == "win32":
        script = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$picker = New-Object System.Windows.Forms.FolderBrowserDialog; "
            "if ($picker.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) "
            "{ [Console]::Write($picker.SelectedPath) }"
        )
        command = ["powershell", "-NoProfile", "-STA", "-Command", script]
    elif sys.platform == "darwin":
        command = ["osascript", "-e", 'POSIX path of (choose folder with prompt "Choose a download folder")']
    elif shutil.which("zenity"):
        command = ["zenity", "--file-selection", "--directory", "--title=Choose a download folder", f"--filename={initial}/"]
    elif shutil.which("kdialog"):
        command = ["kdialog", "--getexistingdirectory", str(initial), "Choose a download folder"]
    else:
        raise RuntimeError("Системное окно выбора папки недоступно. Введите путь вручную.")

    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"Не удалось открыть окно выбора папки: {exc}") from exc
    selected = result.stdout.strip()
    if selected:
        folder = Path(selected).expanduser().resolve()
        if folder.is_dir():
            return str(folder)
        raise RuntimeError("Выбранная папка больше не существует.")
    if result.returncode not in (0, 1) or "cannot open display" in result.stderr.lower():
        raise RuntimeError("Не удалось выбрать папку: " + result.stderr.strip()[-300:])
    return None
