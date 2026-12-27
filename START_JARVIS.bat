@echo off
title J.A.R.V.I.S. Bilingual Voice Assistant
cd /d "%~dp0"
set PYTHONPATH=%~dp0src
echo Starting JARVIS HUD (English + Telugu + Tenglish)...
python -m jarvis serve --port 8090 --open-browser
pause
