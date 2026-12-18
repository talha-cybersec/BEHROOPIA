@echo off
setlocal
title BEHROOPIA Discord Bot
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "VPY=%~dp0.venv\Scripts\python.exe"
if not exist ".venv\installed.ok" (
  echo Run START_BEHROOPIA.bat once first. It installs everything.
  goto end
)
if not defined DISCORD_TOKEN set /p "DISCORD_TOKEN=Paste your Discord bot token and press Enter: "
cls
echo Starting the Discord bot. Keep this window open. Press Ctrl+C to stop.
"%VPY%" discord_bot.py
:end
echo.
pause
endlocal
