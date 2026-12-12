@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv
  if errorlevel 1 python -m venv .venv
)
if errorlevel 1 exit /b 1
if not exist .venv\.requirements-installed goto install_deps
fc /b requirements.txt .venv\.requirements-installed >nul
if errorlevel 1 goto install_deps
goto deps_ready
:install_deps
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
copy /y requirements.txt .venv\.requirements-installed >nul
:deps_ready
.venv\Scripts\python.exe install_launcher.py
if errorlevel 1 exit /b 1
set "PATH=%CD%\.venv\Scripts;%PATH%"
.venv\Scripts\python.exe run.py
