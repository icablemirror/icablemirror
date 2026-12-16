"""Zapisuje dokładne wersje i sumy kontrolne wszystkich bibliotek w plikach *.lock.

Uruchom po zmianie requirements*.txt. Bazą są wersje zainstalowane w .venv, czyli te przetestowane.
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIP = [sys.executable, "-m", "pip", "--disable-pip-version-check"]


def lock(target: str, *sources: str) -> None:
    with tempfile.TemporaryDirectory() as folder:
        constraints, report = Path(folder, "constraints.txt"), Path(folder, "report.json")
        constraints.write_bytes(subprocess.run([*PIP, "freeze"], check=True, capture_output=True).stdout)
        arguments = [part for source in sources for part in ("-r", str(ROOT / source))]
        subprocess.run(
            [*PIP, "install", "--quiet", "--ignore-installed", "--dry-run", "--report", str(report),
             "-c", str(constraints), *arguments],
            check=True,
        )
        packages = json.loads(report.read_text("utf-8"))["install"]
    lines = sorted(
        f"{item['metadata']['name'].lower()}=={item['metadata']['version']} "
        f"--hash=sha256:{item['download_info']['archive_info']['hashes']['sha256']}"
        for item in packages
    )
    header = "# Wygenerowane przez tools/lock.py dla Pythona 3.12 w 64-bitowym Windows\n"
    (ROOT / target).write_text(header + "\n".join(lines) + "\n", "utf-8")
    print(target, len(lines))


if __name__ == "__main__":
    lock("requirements.lock", "requirements.txt")
    lock("requirements-build.lock", "requirements.txt", "requirements-build.txt")
