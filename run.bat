@echo off
rem Starts Desktop Cat. On the first run it creates a private Python
rem environment in .venv and installs PySide6 into it (needs internet once).
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" goto :check_deps

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
    where python >nul 2>nul && set "PY=python"
)
if not defined PY goto :no_python

echo First run: creating a Python environment in .venv ...
%PY% -m venv .venv
if errorlevel 1 goto :no_python

:check_deps
".venv\Scripts\python.exe" -c "import PySide6" >nul 2>nul
if not errorlevel 1 goto :launch
echo Installing requirements (one time only) ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :pip_failed

:launch
rem pythonw = no console window. Extra arguments (e.g. --debug) are passed on.
start "" ".venv\Scripts\pythonw.exe" "%~dp0main.py" %*
exit /b 0

:no_python
echo.
echo Python 3.10 or newer was not found.
echo Install it from https://www.python.org/downloads/ (tick "Add python.exe to PATH")
echo and run this file again.
pause
exit /b 1

:pip_failed
echo.
echo Installing the requirements failed. Check your internet connection and try again.
pause
exit /b 1
