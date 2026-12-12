@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  python -m venv .venv
  if errorlevel 1 goto fail
)
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
.venv\Scripts\python.exe setup_demo.py
if errorlevel 1 goto fail
echo Setup selesai. Instal LibreOffice jika belum tersedia, lalu Jalankan_Rapor.bat.
pause
exit /b 0
:fail
echo Setup gagal. Periksa pesan kesalahan.
pause
exit /b 1
