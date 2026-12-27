@echo off
title J.A.R.V.I.S. Floating Arc Reactor HUD (EN + TE)
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONPATH=%~dp0src
echo Launching floating Iron-Man Arc Reactor overlay + hands-free mic...
python -m jarvis hud --lang en-IN
pause
