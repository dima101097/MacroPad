@echo off
cd /d "%~dp0"
echo ============================================
echo   Building MacroPad.exe (PyInstaller)
echo ============================================

echo [1/4] Installing dependencies...
py -3 -m pip install -r requirements.txt pyinstaller --quiet
if errorlevel 1 goto :err

echo [2/4] Generating icon...
py -3 make_icon.py
if errorlevel 1 goto :err

echo [3/4] Compiling (this may take a few minutes)...
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed --name MacroPad --icon icon.ico app.py
if errorlevel 1 goto :err

echo [4/4] Done!
echo.
echo   File: %~dp0dist\MacroPad.exe
echo   Profiles folder is created next to the exe.
echo.
pause
exit /b 0

:err
echo.
echo *** BUILD FAILED - see messages above ***
pause
exit /b 1
