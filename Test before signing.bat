@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist ".venv\ready-046.flag" call Setup.bat /auto
if not exist ".venv\ready-046.flag" goto failed
".venv\Scripts\python.exe" -m unittest discover
if errorlevel 1 goto failed
echo Tests passed. No signing or publishing was performed.
pause
exit /b 0
:failed
echo Testing stopped. Keep logs private. Do not sign yet.
pause
exit /b 1
