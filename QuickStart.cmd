@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "RUN=results\practice-%RANDOM%-%RANDOM%"
py -3.13 -V >nul 2>&1
if errorlevel 1 (
    set "PY=python"
) else (
    set "PY=py -3.13"
)
%PY% -c "import sys;sys.exit(sys.version_info[:2]!=(3,13))"
if errorlevel 1 (
    echo Python 3.13 is required. Install Python 3.13.9 and try again.
    if /i not "%~1"=="--check" pause
    exit /b 1
)
%PY% compete.py practice --a hard --b medium --maps 100 --jobs 4 --out "%RUN%"
if errorlevel 1 goto failed
%PY% compete.py verify "%RUN%"
if errorlevel 1 goto failed
if /i "%~1"=="--check" exit /b 0
start "" "%RUN%\index.html"
exit /b 0
:failed
echo Run failed. See output above.
if /i not "%~1"=="--check" pause
exit /b 1
