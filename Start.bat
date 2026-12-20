@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto install
if not exist ".venv\ready-046.flag" goto install
fc /b windows.lock ".venv\installed.lock" >nul 2>&1
if errorlevel 1 goto install
goto launch
:install
call "%~dp0Setup.bat" /auto
if errorlevel 1 exit /b 1
:launch
".venv\Scripts\python.exe" -I launcher.py
if errorlevel 1 (
 echo The Chronicler stopped with an error. Keep errors private.
 pause
 exit /b 1
)
exit /b 0
