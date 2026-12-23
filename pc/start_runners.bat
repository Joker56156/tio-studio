@echo off
rem Starts both job lanes with no window. Safe to run twice.
cd /d "%~dp0"
start "" /b "%~dp0..\.venv\Scripts\pythonw.exe" runner.py --lane 1
start "" /b "%~dp0..\.venv\Scripts\pythonw.exe" runner.py --lane 2
