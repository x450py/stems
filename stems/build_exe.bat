@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo Python n'est pas trouve dans le PATH.
    pause
    exit /b 1
)
python -m pip show pyinstaller >nul 2>nul
if %errorlevel% neq 0 python -m pip install -U pyinstaller
if exist "build" rmdir /s /q "build"
if exist "dist\SeparateurStems" rmdir /s /q "dist\SeparateurStems"
python -m PyInstaller --noconfirm --clean --onedir --windowed --name "SeparateurStems" --paths "." gui_stems.py
if exist "presets_profiles.json" copy /y "presets_profiles.json" "dist\SeparateurStems\presets_profiles.json" >nul
echo Termine ! Executable : dist\SeparateurStems\SeparateurStems.exe
pause
