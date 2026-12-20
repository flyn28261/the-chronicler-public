@echo off
setlocal
cd /d "%~dp0"
echo Installing The Chronicler v0.4.6...
where py >nul 2>nul
if errorlevel 1 goto no_python
py -3.12 -c "import struct; assert struct.calcsize('P') == 8" >nul 2>nul
if errorlevel 1 goto no_python
if exist ".venv\ready-046.flag" del /q ".venv\ready-046.flag"
py -3.12 -m venv .venv >setup.log 2>&1
if errorlevel 1 goto fail
set "SOURCE="
if exist "wheels\*.whl" set "SOURCE=--no-index --find-links=wheels"
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check %SOURCE% --require-hashes --only-binary=:all: -r windows.lock >>setup.log 2>&1
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip check >>setup.log 2>&1
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -c "import tkinter, pyaudiowpatch, numpy, openai, pypdf, markdown_it, cryptography" >>setup.log 2>&1
if errorlevel 1 goto fail
copy /y windows.lock ".venv\installed.lock" >nul
if errorlevel 1 goto fail
echo ready>".venv\ready-046.flag"
echo Setup complete.
if /i not "%~1"=="/auto" pause
exit /b 0
:no_python
echo Python 3.12 64-bit is required. Run py install 3.12 first.
pause
exit /b 1
:fail
echo Installation failed. See setup.log in this folder.
echo Keep setup.log private.
pause
exit /b 1
