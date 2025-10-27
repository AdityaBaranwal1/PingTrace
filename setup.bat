@echo off
REM Setup script for WiFi Ping Monitor
echo.
echo ====================================
echo WiFi Ping Monitor - Setup
echo ====================================
echo.

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo.
    echo Please install Python from: https://www.python.org/
    echo Make sure to check "Add Python to PATH" during installation
    echo.
    pause
    exit /b 1
)

echo Python found!
python --version

REM Ask to install dependencies
echo.
echo Do you want to install visualization dependencies? (matplotlib)
echo This is optional but recommended for graphs.
echo.
set /p install="Install matplotlib? (y/n) "

if /i "%install%"=="y" (
    echo Installing matplotlib...
    pip install matplotlib
    if errorlevel 1 (
        echo Warning: Could not install matplotlib
        echo You can still use the monitor and analysis tools
    ) else (
        echo Successfully installed matplotlib
    )
)

echo.
echo ====================================
echo Setup Complete!
echo ====================================
echo.
echo Quick Start:
echo   1. Run: test-wifi.bat 60
echo   2. Wait for 60 minutes
echo   3. Switch to Powerline Ethernet
echo   4. Run: test-powerline.bat 60
echo   5. Run: compare.bat
echo.
echo For more info, see QUICKSTART.txt
echo.
pause
