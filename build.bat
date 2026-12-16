@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Najpierw uruchom install.bat
    exit /b 1
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements-build.txt || exit /b 1
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean iCableMirror.spec || exit /b 1
echo Gotowe: dist\iCableMirror\iCableMirror.exe