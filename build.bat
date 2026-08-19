@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo  ocgmonitor build script (PyInstaller one-file exe)
echo ============================================
echo.

echo [1/3] Installing dependencies...
python -m pip install -q -r requirements.txt pyinstaller || goto :err

echo [2/3] Building single-file exe (no console, app icon)...
python -m PyInstaller --noconfirm --clean --onefile --noconsole --name ocgmonitor ^
  --add-data "app\web;app\web" ^
  --add-data "assets;assets" ^
  --icon assets\ocgmonitor.ico ^
  --collect-submodules webview ^
  --hidden-import clr ^
  --hidden-import pythonnet ^
  --hidden-import pystray ^
  --exclude-module numpy ^
  --exclude-module cryptography ^
  --exclude-module PIL._avif ^
  entry.py || goto :err

echo [3/3] Done!
echo.
echo Output: dist\ocgmonitor.exe
echo Data dir: first run creates data\ next to the exe
echo.
pause
exit /b 0

:err
echo.
echo Build failed, check errors above
pause
exit /b 1
