# Pełne wydanie z zatwierdzonego kodu: testy, budowanie od zera, sprawdzenie programu, paczki i strona.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
Push-Location $root
try {
    if (git status --porcelain) { throw 'Są niezatwierdzone zmiany. Wydanie musi odpowiadać kodowi w repozytorium.' }
    & $python -m pip install --disable-pip-version-check -q --require-hashes -r requirements-build.lock
    if ($LASTEXITCODE) { throw 'Nie udało się zainstalować bibliotek.' }
    & $python -m unittest discover -s tests -t .
    if ($LASTEXITCODE) { throw 'Testy nie przeszły.' }
    & $python -m PyInstaller --noconfirm --clean --log-level WARN iCableMirror.spec
    if ($LASTEXITCODE) { throw 'Budowanie nie powiodło się.' }
    & (Join-Path $PSScriptRoot 'check-exe.ps1')
    & (Join-Path $PSScriptRoot 'package.ps1')
    & (Join-Path $root 'site\build-site.ps1')
    "Wydanie z wersji kodu $(git rev-parse --short HEAD)"
} finally { Pop-Location }
