# Budowanie: build.bat
import re
from importlib.metadata import PackageNotFoundError, distribution

from pathlib import Path

from PyInstaller.utils.win32 import winmanifest
from PyInstaller.utils.hooks import collect_all, collect_data_files, copy_metadata

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo,
)

VERSION = re.search(r'__version__ = "(.+?)"', Path("icablemirror/__init__.py").read_text("utf-8"))[1]
NUMBERS = tuple(int(n) for n in (VERSION.split(".") + ["0"] * 4)[:4])
DETAILS = {
    "FileDescription": "iCableMirror", "ProductName": "iCableMirror", "OriginalFilename": "iCableMirror.exe",
    "FileVersion": VERSION, "ProductVersion": VERSION, "LegalCopyright": "GPL-3.0",
}


def dependencies(root):
    """Nazwy wszystkich zainstalowanych pakietów, od których zależy `root`."""
    found, queue = {}, [root]
    while queue:
        name = re.sub(r"[-_.]+", "-", queue.pop()).lower()
        if name in found:
            continue
        try:
            found[name] = distribution(name)
        except PackageNotFoundError:
            continue  # zależność opcjonalna albo dla innego systemu
        queue += [re.match(r"[\w.-]+", requirement)[0] for requirement in found[name].requires or []]
    return found.values()


def import_packages(dist):
    return {
        file.parts[0]
        for file in dist.files or []
        if len(file.parts) == 2 and file.name == "__init__.py" and file.parts[0].isidentifier()
    }


# Narzędzia programistyczne i instalacyjne z zależności: tysiące plików, których program nie używa.
UNUSED = {"jedi", "parso", "setuptools", "pip", "adodbapi", "isapi", "pythonwin", "win32com", "win32comext"}
# Dźwięk odtwarza Windows, a ikona jest w BMP, więc z pygame wystarczą okno i czcionki.
UNUSED_PYGAME = {f"pygame.{name}" for name in ("mixer", "mixer_music", "imageext", "_freetype", "freetype", "ftfont")}
PYGAME_LIBRARIES = {"sdl2.dll", "sdl2_ttf.dll", "freetype.dll"}
REPLACED = {"pytun_pmd3"}  # zamiast niej folder stubs

datas, binaries, hiddenimports = [], [], []
datas += [(f"icablemirror/{name}", "icablemirror") for name in ("icon.bmp", "apple-root-ca.pem")]
# Pakiety ładowane dynamicznie: polecenia CLI, zasoby podglądu i biblioteki natywne tunelu.
for package in ("pymobiledevice3", "developer_disk_image", "qh3", "sslpsk_pmd3", "typer_injector"):
    d, b, h = collect_all(package)
    datas += d
    binaries += b
    hiddenimports += h
# Wiele zależności czyta własne pliki danych przy imporcie (np. pykdebugparser).
for dist in dependencies("pymobiledevice3"):
    for package in import_packages(dist) - UNUSED - REPLACED:
        datas += collect_data_files(package)
datas += copy_metadata("pymobiledevice3", recursive=True)

a = Analysis(
    ["icablemirror/__main__.py"],
    pathex=["stubs", "."],  # stubs ma pierwszeństwo przed zainstalowanymi pakietami
    datas=datas,
    binaries=binaries,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "matplotlib", "numpy", *UNUSED, *UNUSED_PYGAME],
)


def needed(entry):
    """Hak pygame dokłada wszystkie jego biblioteki DLL, także nieużywane kodeki."""
    source = Path(entry[1])
    if source.suffix.lower() != ".dll" or source.parent.name != "pygame":
        return True
    return source.name.lower() in PYGAME_LIBRARIES


a.binaries = [entry for entry in a.binaries if needed(entry)]
# Sklep sprawdza, czy program zapowiada ostry obraz na ekranach o dużej rozdzielczości w manifeście.
MANIFEST = winmanifest._DEFAULT_MANIFEST_XML.decode().replace(
    "<windowsSettings>",
    '<windowsSettings><dpiAwareness xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">'
    "PerMonitorV2</dpiAwareness>",
)

exe = EXE(
    PYZ(a.pure),
    a.scripts,
    exclude_binaries=True,
    name="iCableMirror",
    console=False,
    icon="icablemirror/icon.ico",
    manifest=MANIFEST,
    version=VSVersionInfo(
        ffi=FixedFileInfo(filevers=NUMBERS, prodvers=NUMBERS),
        kids=[
            StringFileInfo([StringTable("040904B0", [StringStruct(k, v) for k, v in DETAILS.items()])]),
            VarFileInfo([VarStruct("Translation", [0x0409, 1200])]),
        ],
    ),
    upx=False,  # kompresja UPX częściej wywołuje fałszywe alarmy antywirusów
)
# Folder zamiast jednego pliku: program nie rozpakowuje się przy każdym starcie.
COLLECT(exe, a.binaries, a.datas, upx=False, name="iCableMirror")
