$ErrorActionPreference = 'Stop'
$server = Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $server) { Write-Host 'Server tidak sedang berjalan.'; exit 0 }
$process = Get-CimInstance Win32_Process -Filter ('ProcessId='+$server.OwningProcess)
$expected = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not $process -or -not $process.CommandLine -or $process.CommandLine.IndexOf($expected,[StringComparison]::OrdinalIgnoreCase) -lt 0 -or $process.CommandLine -notmatch '\bapp\.py\b') { throw 'Port 8765 digunakan proses lain. Tidak ada proses dihentikan.' }
if ((Read-Host 'Pastikan seluruh perubahan tersimpan dan tidak ada generate berjalan. Ketik STOP untuk menghentikan Rapor TK') -cne 'STOP') { Write-Host 'Dibatalkan.'; exit 0 }
Stop-Process -Id $server.OwningProcess
Write-Host 'Server Rapor TK dihentikan.'
