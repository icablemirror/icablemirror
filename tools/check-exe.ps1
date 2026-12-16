# Sprawdza gotowy program: zawartość paczki, wersję, proces pomocniczy i otwarcie okna.
param([string]$Exe = (Join-Path (Split-Path $PSScriptRoot) 'dist\iCableMirror\iCableMirror.exe'))
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
if (Get-Process iCableMirror -ErrorAction SilentlyContinue) { throw 'iCableMirror jest uruchomiony. Zamknij go i spróbuj ponownie.' }

$version = [regex]::Match([IO.File]::ReadAllText((Join-Path $root 'icablemirror\__init__.py')), '__version__ = "(.+?)"').Groups[1].Value
$built = (Get-Item $Exe).VersionInfo.ProductVersion
if ($built -ne $version) { throw "Program ma wersję $built, a kod $version." }

$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { $python = 'python' }  # serwer testów nie ma .venv
& $python (Join-Path $PSScriptRoot 'check_package.py') (Split-Path $Exe)
if ($LASTEXITCODE) { throw 'Paczka zawiera pliki, których nie powinno w niej być.' }

$output = [IO.Path]::GetTempFileName()
try {
    $engine = Start-Process $Exe '--engine', 'version' -RedirectStandardOutput $output -PassThru -WindowStyle Hidden
    if (-not $engine.WaitForExit(60000)) { $engine.Kill(); throw 'Proces pomocniczy nie zakończył się w 60 s.' }
    $library = ([string](Get-Content $output -Raw)).Trim()
    $locked = (Select-String -Path (Join-Path $root 'requirements.lock') -Pattern '^pymobiledevice3==(\S+)').Matches[0].Groups[1].Value
    if ($library -ne $locked) { throw "Proces pomocniczy podał '$library' zamiast wersji $locked." }
} finally { Remove-Item $output }

$app = Start-Process $Exe -PassThru
$deadline = (Get-Date).AddSeconds(30)
do { Start-Sleep -Milliseconds 500; $app.Refresh() } until ($app.HasExited -or $app.MainWindowTitle -like 'iPhone*' -or (Get-Date) -gt $deadline)
if ($app.HasExited) { throw "Program zakończył się od razu, kod $($app.ExitCode)." }
if ($app.MainWindowTitle -notlike 'iPhone*') { $app.Kill(); throw 'Okno nie otworzyło się w 30 s.' }
Start-Sleep 3
[void]$app.CloseMainWindow()
if (-not $app.WaitForExit(30000)) { $app.Kill(); throw 'Program nie zamknął się w 30 s.' }
if ($app.ExitCode) { throw "Program zakończył się kodem $($app.ExitCode)." }
"Program $version działa: okno, proces pomocniczy i zamykanie."
