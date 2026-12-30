@echo off
setlocal
cd /d "%~dp0"
set "LAB_ENV=%LOCALAPPDATA%\SPE-Startup-Lab\venv"
set "LAB_PY="
set "BASE="
if defined VIRTUAL_ENV call :probe "%VIRTUAL_ENV%\Scripts\python.exe"
if not defined LAB_PY if exist ".venv\Scripts\python.exe" call :probe ".venv\Scripts\python.exe"
if not defined LAB_PY if exist "%LAB_ENV%\Scripts\python.exe" call :probe "%LAB_ENV%\Scripts\python.exe"
if not defined LAB_PY call :probe python
if defined LAB_PY goto run
for /f "delims=" %%P in ('py -3.12 -c "import sys; print(sys.executable)" 2^>nul') do call :probe "%%P"
if defined LAB_PY goto run
if not defined BASE (
    echo Install 64-bit Python 3.12 and run Start-Web.cmd again.
    goto failed
)
echo Startup Lab requires Unicorn 2.1.4, Capstone, pyelftools and NumPy.
echo Local Python environment: "%LAB_ENV%"
choice /C YN /M "Install requirements.txt into this environment"
if errorlevel 2 exit /b 1
if errorlevel 1 goto install
exit /b 1

:install
if not exist "%LAB_ENV%\Scripts\python.exe" "%BASE%" -m venv "%LAB_ENV%"
if not exist "%LAB_ENV%\Scripts\python.exe" goto failed
"%LAB_ENV%\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
call :probe "%LAB_ENV%\Scripts\python.exe"
if not defined LAB_PY goto failed

:run
echo Starting web simulator with "%LAB_PY%"
"%LAB_PY%" web_lab.py %*
if not errorlevel 1 exit /b 0
:failed
echo See README.md for manual Python setup.
pause
exit /b 1

:probe
"%~1" -c "import sys; sys.exit(sys.maxsize < 2**32)" >nul 2>&1
if errorlevel 1 exit /b 0
set "BASE=%~1"
"%~1" -c "import unicorn,capstone,elftools,numpy,sys; sys.exit(unicorn.__version__ != '2.1.4')" >nul 2>&1
if not errorlevel 1 set "LAB_PY=%~1"
exit /b 0
