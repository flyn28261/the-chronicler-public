@echo off
cd /d "%~dp0"
if not exist ".venv\ready-046.flag" call Setup.bat /auto
if errorlevel 1 goto end
".venv\Scripts\python.exe" -I tools\sign_window.py
:end
pause
