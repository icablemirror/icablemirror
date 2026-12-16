"""Proces pomocniczy: ten sam program uruchomiony jako polecenie pymobiledevice3."""

from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path

from .stopsignal import interrupt_on_signal

FLAG = "--engine"
PASSWORD_VARIABLE = "ICABLEMIRROR_PASSWORD"


def command(*args: str) -> list[str]:
    """Wiersz poleceń procesu pomocniczego."""
    if getattr(sys, "frozen", False):
        return [sys.executable, FLAG, *args]
    # Aplikacja działa pod pythonw, a proces potomny potrzebuje zwykłego wyjścia.
    return [str(Path(sys.executable).with_name("python.exe")), "-m", "icablemirror", FLAG, *args]


def arguments(args: list[str]) -> list[str]:
    """Dokłada hasło ze środowiska: wiersz poleceń widzą inne programy i zapisują logi zabezpieczeń."""
    password = os.environ.pop(PASSWORD_VARIABLE, None)
    return [*args, f"--password={password}"] if password else args


def run() -> int:
    _open_streams()
    interrupt_on_signal()
    sys.argv = ["pymobiledevice3", *arguments(sys.argv[2:])]
    try:
        from pymobiledevice3.__main__ import main

        return main() or 0
    except Exception:
        # Bez tego program okienkowy pokazuje okno błędu zamiast zapisać go w logu.
        traceback.print_exc()
        return 1


def _open_streams() -> None:
    """Program okienkowy nie dostaje od Pythona standardowych strumieni, choć uchwyt pliku logu istnieje."""
    if sys.stdout is None:
        import ctypes
        import msvcrt

        get_handle = ctypes.windll.kernel32.GetStdHandle
        get_handle.restype = ctypes.c_void_p
        descriptor = msvcrt.open_osfhandle(get_handle(-11), os.O_APPEND)
        sys.stdout = sys.stderr = open(descriptor, "w", encoding="utf-8", errors="replace", buffering=1)
    if sys.stdin is None:
        sys.stdin = open(os.devnull)
