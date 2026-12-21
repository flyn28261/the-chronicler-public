@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
if not exist "tools\windowed.py" goto incomplete
if not exist ".venv\Scripts\python.exe" goto install
if not exist ".venv\Scripts\pythonw.exe" goto install
if not exist ".venv\ready-046.flag" goto install
fc /b windows.lock ".venv\installed.lock" >nul 2>&1
if errorlevel 1 goto install
goto launch
:install
call "%~dp0Setup.bat" /auto
if errorlevel 1 exit /b 1
:launch
start "" ".venv\Scripts\pythonw.exe" -I "tools\windowed.py"
if errorlevel 1 goto failed
exit /b 0
:incomplete
echo Missing tools\windowed.py. Extract the entire launcher patch beside Start.bat.
pause
exit /b 1
:failed
echo The Chronicler could not start. Run Setup.bat and try again.
pause
exit /b 1
