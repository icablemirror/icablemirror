# Składa paczkę MSIX w dist\store. Nazwę i wydawcę dla Microsoft Store podaje Partner Center (Product identity).
param(
    [string]$Name = 'iCableMirror.Test',
    [string]$Publisher = 'CN=iCableMirror Test',
    [string]$PublisherName = 'icablemirror'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$app = Join-Path $root 'dist\iCableMirror'
$out = Join-Path $root 'dist\store'
$makeappx = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10\App Certification Kit\makeappx.exe'
if (-not (Test-Path $makeappx)) { throw 'Brak makeappx.exe. Zainstaluj z Windows SDK część Windows App Certification Kit.' }
$exe = Join-Path $app 'iCableMirror.exe'
if (-not (Test-Path $exe)) { throw 'Brak dist\iCableMirror\iCableMirror.exe. Uruchom najpierw build.bat.' }

$version = [regex]::Match([IO.File]::ReadAllText((Join-Path $root 'icablemirror\__init__.py')), '__version__ = "(.+?)"').Groups[1].Value
if ((Get-Item $exe).VersionInfo.ProductVersion -ne $version) { throw 'Program ma inną wersję niż kod. Zbuduj go ponownie.' }
$numbers = @($version.Split('.')) + '0', '0'  # sklep wymaga czterech liczb i zera na końcu
$values = @{
    NAME = $Name; PUBLISHER = $Publisher; PUBLISHER_NAME = $PublisherName
    VERSION = ($numbers[0..2] + '0') -join '.'
}
$manifest = [IO.File]::ReadAllText((Join-Path $root 'store\AppxManifest.xml'))
foreach ($key in $values.Keys) { $manifest = $manifest.Replace("{{$key}}", [Security.SecurityElement]::Escape($values[$key])) }

$staging = Join-Path ([IO.Path]::GetTempPath()) ('iCableMirror-' + [guid]::NewGuid())
try {
    Copy-Item $app $staging -Recurse
    Copy-Item (Join-Path $root 'store\assets') $staging -Recurse
    Copy-Item (Join-Path $root 'LICENSE') (Join-Path $staging 'LICENSE.txt')
    & (Join-Path $root '.venv\Scripts\python.exe') (Join-Path $PSScriptRoot 'notices.py') (Join-Path $staging 'THIRD-PARTY.txt')
    if ($LASTEXITCODE) { throw 'Nie udało się zebrać licencji bibliotek.' }
    [IO.File]::WriteAllText((Join-Path $staging 'AppxManifest.xml'), $manifest)
    New-Item -ItemType Directory -Force $out | Out-Null
    $package = Join-Path $out "iCableMirror-$version.msix"
    $log = & $makeappx pack /o /h SHA256 /d $staging /p $package
    if ($LASTEXITCODE) { $log | Select-Object -Last 15; throw 'Nie udało się złożyć paczki MSIX.' }
} finally { if (Test-Path $staging) { Remove-Item $staging -Recurse -Force } }
"Paczka: $package ($([math]::Round((Get-Item $package).Length / 1MB)) MB), $Name, $Publisher"
