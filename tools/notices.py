"""Składa plik z licencjami wszystkich bibliotek dołączonych do programu: python tools/notices.py PLIK"""

import sys
from importlib.metadata import Distribution, distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULE = "=" * 80
NOT_SHIPPED = {"pytun-pmd3"}  # w programie zastępuje ją folder stubs
INTRO = """iCableMirror: third-party software

iCableMirror is free software under GPL-3.0 (LICENSE.txt). It includes the components
listed below, each under its own licence. Source code of every Python package in the
exact version used here: https://pypi.org/project/NAME/VERSION/#files

Native libraries inside the "av" package (PyAV)
  FFmpeg 9.1 (reports LGPL version 3 or later)   https://ffmpeg.org/download.html
  x264 (GPL-2.0 or later)                        https://code.videolan.org/videolan/x264
  x265 4.3+1-e9b8812 (GPL-2.0 or later)          https://bitbucket.org/multicoreware/x265_git
  dav1d, SVT-AV1, libvpx, libwebp, libvmaf, Opus, LAME, oneVPL, libass, FreeType, HarfBuzz,
  FriBidi, libunibreak, zlib, libiconv, GCC runtime libraries
  Build recipes with the exact versions, source addresses and patches:
                                                 https://github.com/PyAV-Org/pyav-ffmpeg

Native libraries inside the "pygame-ce" package
  SDL2, SDL2_ttf (zlib licence)                  https://github.com/libsdl-org
  FreeType
  Source and build recipes: https://github.com/pygame-community/pygame-ce

Program runtime
  Python 3.12 (PSF licence)                      https://www.python.org/downloads/source/
  PyInstaller bootloader (GPL-2.0 with an exception for bundled programs)
                                                 https://github.com/pyinstaller/pyinstaller
"""


def licence_name(dist: Distribution) -> str:
    meta = dist.metadata
    if expression := meta.get("License-Expression"):
        return expression
    classifiers = [c.rpartition(" :: ")[2] for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    short = (meta.get("License") or "").strip().splitlines()
    return ", ".join(classifiers) or (short[0] if short else "see the project page")


def licence_texts(dist: Distribution) -> list[str]:
    names = ("licen", "copying", "notice")
    files = [f for f in dist.files or [] if ".dist-info" in f.parts[0] and any(n in f.name.lower() for n in names)]
    if dist.metadata["Name"] == "pygame-ce":  # paczka trzyma licencję w dokumentacji
        files = [f for f in dist.files or [] if f.name == "LGPL.txt"]
    texts = [f.locate().read_text("utf-8", "replace").strip() for f in files if f.locate().is_file()]
    return list(dict.fromkeys(texts))


def main(target: Path) -> None:
    lines = (ROOT / "requirements.lock").read_text("utf-8").splitlines()
    packages = [distribution(line.partition("==")[0]) for line in lines if "==" in line]
    for dist, line in zip(packages, (line for line in lines if "==" in line), strict=True):
        wanted = line.partition("==")[2].split()[0]
        if dist.version != wanted:
            raise SystemExit(f"{dist.name}: zainstalowana wersja {dist.version}, a w requirements.lock {wanted}")
    packages = [d for d in packages if d.name.lower().replace("_", "-") not in NOT_SHIPPED]
    parts = [INTRO, "Python packages"]
    parts += [f"  {d.name} {d.version}: {licence_name(d)}" for d in packages]
    for dist in packages:
        for text in licence_texts(dist):
            parts += ["", RULE, f"{dist.name} {dist.version}", RULE, "", text]
    target.write_text("\n".join(parts) + "\n", "utf-8")
    missing = [d.name for d in packages if not licence_texts(d)]
    print(f"{target.name}: {len(packages)} pakietów, bez pliku licencji w paczce: {', '.join(missing) or 'brak'}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
