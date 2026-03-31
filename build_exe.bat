@echo off
title RamCleaner — Build EXE
echo.
echo  Building standalone RamCleaner.exe ...
echo  (Requires PyInstaller: pip install pyinstaller)
echo.

pip install pyinstaller --quiet --disable-pip-version-check
pip install psutil      --quiet --disable-pip-version-check

pyinstaller ^
  --onefile ^
  --windowed ^
  --name "RamCleaner" ^
  --icon NONE ^
  --uac-admin ^
  --clean ^
  ram_optimizer.py

echo.
if exist "dist\RamCleaner.exe" (
    echo  [OK] Built: dist\RamCleaner.exe
    echo  Copy that file anywhere and double-click to run — no Python needed.
) else (
    echo  [FAIL] Build failed. Check output above.
)
pause
