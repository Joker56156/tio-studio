@echo off
rem setup.bat laptop    or    setup.bat pc
cd /d "%~dp0"
if /i "%~1"=="laptop" goto ok
if /i "%~1"=="pc" goto ok
echo Use: setup.bat laptop    or    setup.bat pc
exit /b 1
:ok
where py >nul 2>nul || (echo Install Python 3.11 or 3.12 from python.org first. & exit /b 1)
if not exist .venv\Scripts\python.exe (py -3.12 -m venv .venv 2>nul || py -3.11 -m venv .venv || exit /b 1)
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements-%~1.txt || exit /b 1
if not exist config.json copy config.example.json config.json >nul
echo.
echo Done. Set your folders in config.json, then run:
echo   .venv\Scripts\python.exe tools\doctor.py %~1
