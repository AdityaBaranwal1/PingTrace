@echo off
setlocal enabledelayedexpansion

echo.
echo Looking for latest WiFi and Powerline test files...

for /f "delims=" %%F in ('dir /b /od logs\wifi\ping_log_*.csv 2^>nul') do set wifi=%%F
for /f "delims=" %%F in ('dir /b /od logs\powerline\ping_log_*.csv 2^>nul') do set powerline=%%F

if defined wifi if defined powerline (
    echo WiFi test:      !wifi!
    echo Powerline test: !powerline!
    echo.
    python analyze_ping.py --compare "logs\wifi\!wifi!" "logs\powerline\!powerline!" --label1 "WiFi" --label2 "Powerline Ethernet"
) else (
    echo Could not find test results
    echo.
    if not defined wifi echo - WiFi test not found in logs\wifi\
    if not defined powerline echo - Powerline test not found in logs\powerline\
    echo.
    echo Make sure you've run both:
    echo   test-wifi.bat 60
    echo   test-powerline.bat 60
)
