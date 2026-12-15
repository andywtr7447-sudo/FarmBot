@echo off
rem Close the farm bot. It runs as admin, so this asks for admin (click Yes).
net session >nul 2>&1 || (powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs" & exit /b)
powershell -NoProfile -Command "$p = Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*ether_macro.py*' }; if ($p) { $p | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }; Write-Host 'Bot closed.' -ForegroundColor Green } else { Write-Host 'Bot is not running.' -ForegroundColor Yellow }"
timeout /t 2 >nul
