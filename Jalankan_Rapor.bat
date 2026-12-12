@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (echo Virtual environment tidak ditemukan. & pause & exit /b 1)
echo Buka http://127.0.0.1:8765 di browser.
.venv\Scripts\python.exe app.py
pause
