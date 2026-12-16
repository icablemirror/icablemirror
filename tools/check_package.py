"""Sprawdza pliki gotowego programu: python tools/check_package.py FOLDER

Pilnuje, żeby aktualizacja bibliotek nie dołożyła sterowników, obcych programów ani bibliotek bez zabezpieczeń.
"""

import sys
from pathlib import Path

import pefile

AMD64 = 0x8664
DYNAMIC_BASE, NX_COMPAT = 0x40, 0x100  # ASLR i DEP
SCRIPTS = {".bat", ".cmd", ".ps1", ".vbs", ".msi", ".sys", ".inf", ".cat", ".pfx", ".snk"}


def problems(path: Path, name: str) -> list[str]:
    suffix = path.suffix.lower()
    if suffix in SCRIPTS:
        return ["niepotrzebny typ pliku"]
    if suffix not in {".exe", ".dll", ".pyd"}:
        return []
    if suffix == ".exe" and name != "iCableMirror.exe":
        return ["obcy program"]
    if "wintun" in name.lower():
        return ["sterownik sieciowy"]
    with pefile.PE(str(path), fast_load=True) as image:
        flags = image.OPTIONAL_HEADER.DllCharacteristics
        return [
            problem
            for problem, found in (
                ("nie jest 64-bitowy", image.FILE_HEADER.Machine != AMD64),
                ("brak ASLR", not flags & DYNAMIC_BASE),
                ("brak DEP", not flags & NX_COMPAT),
            )
            if found
        ]


def main(folder: Path) -> int:
    files = [path for path in folder.rglob("*") if path.is_file()]
    found = 0
    for path in files:
        name = path.relative_to(folder).as_posix()
        for problem in problems(path, name):
            found += 1
            print(f"{name}: {problem}")
    size = sum(path.stat().st_size for path in files) / 2**20
    print(f"Paczka: {len(files)} plików, {size:.0f} MB, problemów: {found}")
    return 1 if found or not files else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
