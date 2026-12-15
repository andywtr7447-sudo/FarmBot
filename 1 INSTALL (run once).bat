@echo off
cd /d "%~dp0"
echo Installing Python packages for the farm bot...
rem Find python: PATH first, then the py launcher, then the usual install folders.
set "PY="
where python >nul 2>&1 && python --version >nul 2>&1 && set PY=python
if not defined PY where py >nul 2>&1 && set PY=py -3
if not defined PY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python*") do if exist "%%D\python.exe" set PY="%%D\python.exe"
if not defined PY for /d %%D in ("%ProgramFiles%\Python*") do if exist "%%D\python.exe" set PY="%%D\python.exe"
if not defined PY (
  echo Could not find Python. Install it from python.org and tick "Add python.exe to PATH".
  pause
  exit /b 1
)
echo Using: %PY%
%PY% --version
%PY% -m pip install --upgrade pip
%PY% -m pip install opencv-python mss numpy pillow dxcam windows-capture pystray
if errorlevel 1 (
  echo.
  echo Something failed. Send me the red text above.
) else (
  echo.
  echo Done! Now run "2 START BOT.bat".
)
pause
