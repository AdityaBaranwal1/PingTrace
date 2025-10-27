@echo off
setlocal enabledelayedexpansion

echo.
echo Looking for latest test file...
for /f "delims=" %%F in ('dir /b /od logs\ping_log_*.csv 2^>nul ^| findstr /v "^$"') do set latest=%%F

if defined latest (
    echo Analyzing: !latest!
    python analyze_ping.py "logs\!latest!"
) else (
    echo No log files found in logs/ directory
    echo Run test-wifi.bat or test-powerline.bat first
)
