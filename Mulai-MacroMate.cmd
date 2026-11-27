@echo off
setlocal
title MacroMate - Jurnal Gizi
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto deps
py -3.12 -m venv .venv
if errorlevel 1 goto pythonerror
:deps
if exist ".venv\rasa-deps-ok" goto run
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo ok>".venv\rasa-deps-ok"
:run
echo Buka http://127.0.0.1:8000 di browser. Tekan Ctrl+C untuk berhenti.
".venv\Scripts\python.exe" -m uvicorn server.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 goto failed
exit /b 0
:pythonerror
echo Pasang Python 3.12 beserta Python Launcher, lalu buka file ini kembali.
:failed
pause
exit /b 1
