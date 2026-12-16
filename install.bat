@echo off
setlocal
cd /d "%~dp0"

py -3.12 --version >nul 2>&1
if errorlevel 1 (
    echo Brak Pythona 3.12. Pobierz go z https://www.python.org/downloads/
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" py -3.12 -m venv .venv
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --require-hashes -r requirements.lock
if errorlevel 1 goto :error

powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\iCableMirror.lnk'); $s.TargetPath=(Resolve-Path '.venv\Scripts\pythonw.exe').Path; $s.Arguments='-m icablemirror'; $s.WorkingDirectory=(Get-Location).Path; $s.IconLocation=(Resolve-Path 'icablemirror\icon.ico').Path; $s.Save()"
if errorlevel 1 goto :error

echo.
echo Gotowe. Uruchom skrot iCableMirror na pulpicie.
if not "%~1"=="/quiet" pause
exit /b 0

:error
echo.
echo Instalacja nie powiodla sie.
if not "%~1"=="/quiet" pause
exit /b 1
