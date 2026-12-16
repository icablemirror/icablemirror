@echo off
if not exist "%LOCALAPPDATA%\iCableMirror" (
    echo No logs yet. Run iCableMirror.exe first. / Brak logow. Uruchom najpierw iCableMirror.exe.
    pause
    exit /b 1
)
start "" "%LOCALAPPDATA%\iCableMirror"
