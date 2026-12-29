@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv
    if errorlevel 1 goto fail
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import flask,pandas,sklearn,yaml,numpy" 2>nul
if errorlevel 1 (
    "%PY%" -m pip install -r requirements.txt
    if errorlevel 1 goto fail
)
echo Mo http://127.0.0.1:5000 sau khi may chu khoi dong.
"%PY%" app.py
:fail
pause
