@echo off
cd /d "%~dp0"
rem Find pythonw: PATH first, then the py launcher, then the usual install folders.
where pythonw >nul 2>&1 && (start "" pythonw ether_macro.py & exit /b)
where pyw >nul 2>&1 && (start "" pyw -3 ether_macro.py & exit /b)
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python*") do if exist "%%D\pythonw.exe" (start "" "%%D\pythonw.exe" ether_macro.py & exit /b)
for /d %%D in ("%ProgramFiles%\Python*") do if exist "%%D\pythonw.exe" (start "" "%%D\pythonw.exe" ether_macro.py & exit /b)
echo Could not find Python. Install it from python.org and tick "Add python.exe to PATH".
pause
