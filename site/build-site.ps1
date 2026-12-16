# Składa stronę w dist\site. Program i źródła pobiera się z wydania na GitHubie, nie ze strony.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$out = Join-Path $root 'dist\site'
$version = [regex]::Match([IO.File]::ReadAllText((Join-Path $root 'icablemirror\__init__.py')), '__version__ = "(.+?)"').Groups[1].Value
$zip = Join-Path $root "dist\release\iCableMirror-win64-v$version.zip"
$pmd3 = Join-Path $root 'dist\release\pymobiledevice3-*.tar.gz'
if (-not (Test-Path $zip) -or -not (Test-Path $pmd3)) { throw 'Brak plików wydania w dist\release. Uruchom najpierw tools\package.ps1.' }

if (Test-Path $out) { Remove-Item $out -Recurse -Force }
New-Item -ItemType Directory -Force $out | Out-Null
Copy-Item (Join-Path $PSScriptRoot 'fonts') $out -Recurse
Copy-Item (Join-Path $root 'LICENSE') (Join-Path $out 'LICENSE.txt')
# Licencje bierzemy z paczki, żeby strona pokazywała dokładnie to, co dostaje użytkownik.
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [IO.Compression.ZipFile]::OpenRead($zip)
try {
    $entry = $archive.Entries | Where-Object { $_.FullName -replace '\\', '/' -eq "iCableMirror-win64-v$version/THIRD-PARTY.txt" }
    if (-not $entry) { throw 'Paczka nie zawiera THIRD-PARTY.txt.' }
    [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, (Join-Path $out 'THIRD-PARTY.txt'))
} finally { $archive.Dispose() }

$values = @{
    SITE = 'https://icablemirror.web.app'
    REPO = 'https://github.com/icablemirror/icablemirror'
    ZIP  = Split-Path $zip -Leaf
    SIZE = [string][math]::Round((Get-Item $zip).Length / 1MB)
    HASH = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
    PMD3 = (Get-Item $pmd3).Name
    VERSION = $version
}
$strings = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'strings.json')) | ConvertFrom-Json
$pages = @(
    @('template.html', 'pl', 'index.html'), @('template.html', 'en', 'en.html'),
    @('privacy.html', 'pl', 'privacy.html'), @('privacy.html', 'en', 'privacy-en.html')
)
foreach ($page in $pages) {
    $source, $language, $name = $page
    $html = [IO.File]::ReadAllText((Join-Path $PSScriptRoot $source))
    foreach ($entry in $strings.PSObject.Properties) { $html = $html.Replace("[[$($entry.Name)]]", $entry.Value.$language) }
    foreach ($key in $values.Keys) { $html = $html.Replace("{{$key}}", $values[$key]) }
    if ($html -match '\[\[\w+\]\]|\{\{\w+\}\}') { throw "Brak tekstu dla $($Matches[0]) w $name" }
    [IO.File]::WriteAllText((Join-Path $out $name), $html)
}
"Gotowe: $out"
