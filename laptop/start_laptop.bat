@echo off
rem Starts the downloads sorter. Put a shortcut to this file in shell:startup to start it at sign-in.
cd /d "%~dp0"
start "Studio sorter" /min "%~dp0..\.venv\Scripts\python.exe" sorter.py
