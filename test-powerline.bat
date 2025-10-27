@echo off
setlocal

REM Default to 60 minutes if not provided
set "minutes=%~1"
if "%minutes%"=="" set "minutes=60"

set /a seconds=%minutes%*60
echo Testing Powerline Ethernet for %minutes% minutes (%seconds% seconds)...
python ping_monitor.py --output-dir logs/powerline --duration %seconds%
