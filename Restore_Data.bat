@echo off
cd /d "%~dp0"
echo Restore data Rapor TK. Tutup server aplikasi terlebih dahulu.
.venv\Scripts\python.exe backup_restore.py restore
if errorlevel 1 echo Restore gagal. Periksa pesan di atas.
pause
