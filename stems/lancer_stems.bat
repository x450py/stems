@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo Python n'est pas trouve dans le PATH.
    pause
    exit /b 1
)
py -3.12 gui_stems.py
if %errorlevel% neq 0 pause
