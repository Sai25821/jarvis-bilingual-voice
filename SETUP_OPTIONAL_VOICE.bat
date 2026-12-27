@echo off
title Setup Optional Desktop Voice Daemon
cd /d "%~dp0"
echo Installing optional desktop microphone and neural Telugu TTS packages...
pip install -r requirements-voice.txt
echo.
echo Done! Now run: set PYTHONPATH=src ^&^& python -m jarvis listen --lang en-IN
pause
