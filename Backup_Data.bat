@echo off
cd /d "%~dp0"
echo Backup data Rapor TK. Tutup server aplikasi terlebih dahulu.
.venv\Scripts\python.exe backup_restore.py backup
if errorlevel 1 (echo Backup gagal. Periksa pesan di atas.) else (echo Backup tersimpan di folder backups.)
pause
