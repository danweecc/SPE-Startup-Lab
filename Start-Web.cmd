@echo off
cd /d "%~dp0"
python web_lab.py %*
if errorlevel 1 pause
