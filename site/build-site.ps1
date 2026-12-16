# Składa gotową stronę w dist\site: program, źródła, licencja, suma kontrolna.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$out = Join-Path $root 'dist\site'
$files = Join-Path $out 'files'
$app = Join-Path $root 'dist\iCableMirror'
if (-not (Test-Path (Join-Path $app 'iCableMirror.exe'))) { throw 'Brak dist\iCableMirror\iCableMirror.exe. Uruchom najpierw build.bat.' }

$built = (Get-Item (Join-Path $app 'iCableMirror.exe')).LastWriteTime
$newer = Get-ChildItem (Join-Path $root 'icablemirror'), (Join-Path $root 'iCableMirror.spec'), (Join-Path $root 'requirements.lock') -File |
    Where-Object LastWriteTime -gt $built
if ($newer) { throw "Program jest starszy niż kod ($($newer.Name -join ', ')). Zbuduj go ponownie." }

if (Test-Path $out) { Remove-Item $out -Recurse -Force }
New-Item -ItemType Directory -Force $files | Out-Null
Copy-Item (Join-Path $root 'LICENSE') (Join-Path $files 'LICENSE.txt')
Copy-Item (Join-Path $PSScriptRoot 'fonts') $out -Recurse
& (Join-Path $root '.venv\Scripts\python.exe') (Join-Path $root 'tools\notices.py') (Join-Path $files 'THIRD-PARTY.txt')
if ($LASTEXITCODE) { throw 'Nie udało się zebrać licencji bibliotek.' }

$sources = 'icablemirror', 'tests', 'tools', 'site', 'package', 'README.md', 'README.pl.md', 'LICENSE', 'requirements.txt', 'requirements-build.txt',
    'requirements.lock', 'requirements-build.lock', '.github',
    'iCableMirror.spec', 'install.bat', 'build.bat', 'iCableMirror.bat', '.gitignore'
$version = [regex]::Match([IO.File]::ReadAllText((Join-Path $root 'icablemirror\__init__.py')), '__version__ = "(.+?)"').Groups[1].Value
$staging = Join-Path ([IO.Path]::GetTempPath()) ('iCableMirror-' + [guid]::NewGuid())
New-Item -ItemType Directory $staging | Out-Null
try {
    foreach ($item in $sources) { Copy-Item (Join-Path $root $item) $staging -Recurse }
    Get-ChildItem $staging -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
    Compress-Archive (Join-Path $staging '*') (Join-Path $files 'iCableMirror-src.zip')

    # Paczka programu: jeden folder w środku, tak jak w wydaniach scrcpy.
    $name = "iCableMirror-win64-v$version"
    $bundle = Join-Path $staging $name
    Copy-Item $app $bundle -Recurse
    Copy-Item (Join-Path $root 'package\*') $bundle
    Copy-Item (Join-Path $root 'LICENSE') (Join-Path $bundle 'LICENSE.txt')
    Copy-Item (Join-Path $files 'THIRD-PARTY.txt') $bundle
    $zip = Join-Path $files "$name.zip"
    # Compress-Archive pakuje tysiące plików przez wiele minut, ZipFile robi to w kilka sekund.
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::CreateFromDirectory($bundle, $zip, 'Optimal', $true)
} finally {
    Remove-Item $staging -Recurse -Force
}

$requirement = Get-Content (Join-Path $root 'requirements.txt') | Where-Object { $_ -like 'pymobiledevice3==*' }
& (Join-Path $root '.venv\Scripts\python.exe') -m pip download --disable-pip-version-check -q --no-deps --no-binary pymobiledevice3 -d $files $requirement
if ($LASTEXITCODE) { throw 'Nie udało się pobrać źródeł pymobiledevice3.' }
$pmd3 = (Get-ChildItem $files -Filter 'pymobiledevice3-*.tar.gz').Name

$values = @{
    ZIP  = "$name.zip"
    SIZE = [string][math]::Round((Get-Item $zip).Length / 1MB)
    HASH = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
    PMD3 = $pmd3
    VERSION = $version
}
$template = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'template.html'))
$strings = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'strings.json')) | ConvertFrom-Json
foreach ($page in @{ pl = 'index.html'; en = 'en.html' }.GetEnumerator()) {
    $html = $template
    foreach ($entry in $strings.PSObject.Properties) { $html = $html.Replace("[[$($entry.Name)]]", $entry.Value.($page.Key)) }
    foreach ($key in $values.Keys) { $html = $html.Replace("{{$key}}", $values[$key]) }
    if ($html -match '\[\[\w+\]\]|\{\{\w+\}\}') { throw "Brak tekstu dla $($Matches[0]) w $($page.Value)" }
    [IO.File]::WriteAllText((Join-Path $out $page.Value), $html)
}
"Gotowe: $out"
