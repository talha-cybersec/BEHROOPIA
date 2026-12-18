@echo off
setlocal
title BEHROOPIA
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "VPY=%~dp0.venv\Scripts\python.exe"
set "PYEXE="

if not exist "app.py" goto notextracted

if exist "%VPY%" (
  "%VPY%" -c "import sys" >nul 2>&1
  if errorlevel 1 rmdir /s /q ".venv"
)
if exist "%VPY%" goto install

for %%V in (3.12 3.13 3.11 3.14) do (
  if not defined PYEXE (
    py -%%V -c "import sys" >nul 2>&1 && set "PYEXE=py -%%V"
  )
)
if not defined PYEXE (
  python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1 && set "PYEXE=python"
)
if not defined PYEXE goto nopython

echo.
echo [1/4] Creating the Python environment...
%PYEXE% -m venv .venv
if errorlevel 1 goto failed

:install
if exist ".venv\installed.ok" goto pipeline
echo.
echo [2/4] Installing packages. First time only, needs internet, can take several minutes...
"%VPY%" -m pip install --disable-pip-version-check --default-timeout=100 -r requirements.txt
if errorlevel 1 goto failed
echo ok> ".venv\installed.ok"

:pipeline
echo.
echo [3/4] Running the pipeline...
"%VPY%" run_all.py
if errorlevel 1 goto failed

echo.
echo [4/4] Starting the dashboard at http://localhost:8501
echo Keep this window open. Press Ctrl+C to stop.
start "" /b cmd /c "ping -n 9 127.0.0.1 >nul & start http://localhost:8501"
"%VPY%" -m streamlit run app.py --server.headless true --server.port 8501
goto end

:notextracted
echo Please extract the zip file first, then run this file from the extracted folder.
goto end

:nopython
echo Python was not found. Install Python 3.12 from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH" during the install. Then run this file again.
goto end

:failed
echo.
echo Something went wrong. Read the error above, check your internet, and run this file again.

:end
echo.
pause
endlocal
