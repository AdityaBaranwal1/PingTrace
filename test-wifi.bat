@echo off
REM WiFi Ping Monitor - Quick Start Scripts

setlocal enabledelayedexpansion

if "%1"=="" (
    echo.
    echo WiFi Ping Monitor - Quick Start
    echo ================================
    echo.
    echo Usage:
    echo   test-wifi.bat [duration_minutes]      - Test WiFi connection
    echo   test-powerline.bat [duration_minutes] - Test Powerline connection
    echo   analyze.bat                           - Analyze results
    echo   compare.bat                           - Compare WiFi vs Powerline
    echo.
    echo Examples:
    echo   test-wifi.bat 60           - Monitor WiFi for 60 minutes
    echo   test-powerline.bat 30      - Monitor Powerline for 30 minutes
    echo.
    exit /b
)

REM Calculate seconds from minutes
set "minutes=%~1"
if "%minutes%"=="" (
    set "minutes=60"
)
set /a seconds=%minutes%*60

if "%~0"=="%~dp0test-wifi.bat" (
    echo Testing WiFi connection for %minutes% minutes ^(%seconds% seconds^)...
    python ping_monitor.py --output-dir logs/wifi --duration %seconds%
)

if "%~0"=="%~dp0test-powerline.bat" (
    echo Testing Powerline Ethernet for %minutes% minutes ^(%seconds% seconds^)...
    python ping_monitor.py --output-dir logs/powerline --duration %seconds%
)

if "%~0"=="%~dp0analyze.bat" (
    echo.
    echo Analyzing latest WiFi test...
    for /f "delims=" %%F in ('dir /b /od logs\ping_log_*.csv 2^>nul') do set latest=%%F
    if defined latest (
        python analyze_ping.py "logs\!latest!"
    ) else (
        echo No log files found in logs/ directory
    )
)

if "%~0"=="%~dp0compare.bat" (
    echo.
    echo Looking for latest WiFi and Powerline test files...
    for /f "delims=" %%F in ('dir /b /od logs\wifi\ping_log_*.csv 2^>nul') do set wifi=%%F
    for /f "delims=" %%F in ('dir /b /od logs\powerline\ping_log_*.csv 2^>nul') do set powerline=%%F
    
    if defined wifi if defined powerline (
        python analyze_ping.py --compare "logs\wifi\!wifi!" "logs\powerline\!powerline!" --label1 "WiFi" --label2 "Powerline Ethernet"
    ) else (
        echo Could not find test results in logs\wifi\ and logs\powerline\
        echo Make sure you've run both test-wifi.bat and test-powerline.bat
    )
)
