"""Install a per-user command that starts the existing MediaDock venv."""

import os
import shlex
import stat
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def _add_windows_user_path(directory):
    import winreg

    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, "Environment", 0,
                            winreg.KEY_READ | winreg.KEY_WRITE) as key:
        try:
            current, kind = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            current, kind = "", winreg.REG_EXPAND_SZ
        paths = [os.path.normcase(os.path.normpath(os.path.expandvars(part)))
                 for part in current.split(os.pathsep) if part]
        if os.path.normcase(os.path.normpath(str(directory))) not in paths:
            updated = os.pathsep.join(part for part in (current, str(directory)) if part)
            winreg.SetValueEx(key, "Path", 0, kind, updated)
            try:
                import ctypes
                ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000, None)
            except (AttributeError, OSError):
                pass


def _add_unix_user_path(directory):
    if str(directory) in os.environ.get("PATH", "").split(os.pathsep):
        return
    shell = Path(os.environ.get("SHELL", "")).name
    profile = Path.home() / (".zprofile" if shell == "zsh" else ".bashrc" if shell == "bash" else ".profile")
    line = 'export PATH="$HOME/.local/bin:$PATH"'
    try:
        existing = profile.read_text(encoding="utf-8") if profile.exists() else ""
        if line not in existing:
            with profile.open("a", encoding="utf-8") as output:
                output.write(f"\n# MediaDock launcher\n{line}\n")
    except OSError:
        print(f"Add {directory} to your shell PATH manually.", file=sys.stderr)


def install_launcher(target_dir=None, windows=None):
    windows = os.name == "nt" if windows is None else windows
    user_location = target_dir is None
    python = ROOT / ".venv" / ("Scripts/python.exe" if windows else "bin/python")
    if not python.is_file():
        raise FileNotFoundError(f"MediaDock virtual environment is missing: {python}")

    if target_dir is None:
        target_dir = (Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "MediaDock" / "bin"
                      if windows else Path.home() / ".local" / "bin")
    target_dir = Path(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    launcher = target_dir / ("mediadock.cmd" if windows else "mediadock")
    if windows:
        content = f'@echo off\r\n"{python}" "{ROOT / "run.py"}" %*\r\n'
    else:
        content = f'#!/bin/sh\nexec {shlex.quote(str(python))} {shlex.quote(str(ROOT / "run.py"))} "$@"\n'
    launcher.write_text(content, encoding="utf-8")
    if windows:
        _add_windows_user_path(target_dir)
    else:
        launcher.chmod(launcher.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        if user_location:
            _add_unix_user_path(target_dir)
    return launcher


def main():
    try:
        launcher = install_launcher()
    except (OSError, FileNotFoundError) as exc:
        print(f"Could not install the mediadock command: {exc}", file=sys.stderr)
        return 1
    print(f"MediaDock command installed: {launcher}")
    if os.name == "nt":
        print("Open a new terminal, then run: mediadock")
    elif str(launcher.parent) not in os.environ.get("PATH", "").split(os.pathsep):
        print(f"Add {launcher.parent} to PATH, then open a new terminal to run: mediadock")
    else:
        print("Next time, run: mediadock")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
