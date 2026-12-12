@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Virtual environment belum tersedia.
 pause
 exit /b 1
)
rem Use a unique folder to preserve previous outputs.
.venv\Scripts\python.exe -c "import subprocess,sys; from datetime import datetime; out='output/hasil_'+datetime.now().strftime('%%Y%%m%%d_%%H%%M%%S_%%f'); sys.exit(subprocess.call([sys.executable,'-m','report_engine.generator','examples/ahmad.json','examples/maryam.json','--out',out]))"
if errorlevel 1 (echo Generate gagal. Periksa pesan di atas.) else (echo Selesai. Buka folder output.)
pause
