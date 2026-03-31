@echo off
title RamCleaner — Setup & Launch
color 0A
echo.
echo  =============================================
echo   RamCleaner — Windows RAM Optimizer
echo  =============================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo  [ERROR] Python not found. Please install Python 3.8+ from https://python.org
    echo          Make sure to check "Add Python to PATH" during install.
    pause
    exit /b 1
)

echo  [1/2] Installing dependencies...
pip install psutil --quiet --disable-pip-version-check
if errorlevel 1 (
    echo  [ERROR] Failed to install psutil. Check your internet connection.
    pause
    exit /b 1
)

echo  [2/2] Launching RamCleaner...
echo.
python "%~dp0ram_optimizer.py"
if errorlevel 1 (
    echo.
    echo  [ERROR] Something went wrong. Try running as Administrator:
    echo  Right-click this file and choose "Run as administrator"
    pause
)
