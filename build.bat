@echo off
rem Packages Desktop Cat into a Windows executable with PyInstaller.
rem   build.bat           -> dist\DesktopCat\DesktopCat.exe  (folder, starts fast)
rem   build.bat onefile   -> dist\DesktopCat.exe            (single file, starts slower)
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" goto :deps
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
    where python >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo Python 3.10 or newer was not found. Install it from https://www.python.org/downloads/
    pause
    exit /b 1
)
echo Creating a Python environment in .venv ...
%PY% -m venv .venv || goto :failed

:deps
echo Installing build requirements ...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt "pyinstaller>=6.0" || goto :failed

echo Running tests ...
".venv\Scripts\python.exe" -m unittest discover -s tests -t . || goto :failed

set "MODE=--onedir"
if /i "%~1"=="onefile" set "MODE=--onefile"

echo Building (%MODE%) ...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --windowed %MODE% ^
    --name DesktopCat ^
    --icon "assets\icons\cat.ico" ^
    --add-data "assets;assets" ^
    main.py || goto :failed

echo.
if /i "%MODE%"=="--onefile" (
    echo Done: dist\DesktopCat.exe
) else (
    echo Done: dist\DesktopCat\DesktopCat.exe  ^(copy the whole dist\DesktopCat folder^)
)
pause
exit /b 0

:failed
echo.
echo Build failed - see the messages above.
pause
exit /b 1
