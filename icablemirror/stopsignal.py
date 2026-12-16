"""Prośba o łagodne zakończenie procesu potomnego przez nazwane zdarzenie Windows.

Proces bez konsoli nie odbierze Ctrl+C, a ucięty nie zdąży powiedzieć iPhone'owi, że obraz
nie jest już potrzebny: na telefonie zostałaby ikona udostępniania ekranu.
"""

from __future__ import annotations

import ctypes
import os
import secrets
import signal
import threading
from ctypes import wintypes

_VARIABLE = "ICABLEMIRROR_STOP_EVENT"
_SYNCHRONIZE = 0x00100000
_INFINITE = 0xFFFFFFFF

_k = ctypes.WinDLL("kernel32", use_last_error=True)
_k.CreateEventW.restype = _k.OpenEventW.restype = wintypes.HANDLE
_k.CreateEventW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
_k.OpenEventW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
_k.SetEvent.argtypes = _k.CloseHandle.argtypes = [wintypes.HANDLE]
_k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]


class StopSignal:
    """Strona programu: tworzy zdarzenie i przekazuje jego nazwę w środowisku procesu."""

    def __init__(self) -> None:
        self._handle = None
        name = f"Local\\iCableMirror-{secrets.token_hex(16)}"
        self.environment = {_VARIABLE: name}
        self._handle = _k.CreateEventW(None, True, False, name)
        if not self._handle:
            raise ctypes.WinError(ctypes.get_last_error())

    def send(self) -> None:
        _k.SetEvent(self._handle)

    def close(self) -> None:
        if self._handle:
            _k.CloseHandle(self._handle)
            self._handle = None

    __del__ = close


def interrupt_on_signal() -> None:
    """Strona procesu potomnego: zamienia zdarzenie na przerwanie, takie jak po Ctrl+C."""
    handle = _k.OpenEventW(_SYNCHRONIZE, False, os.environ.get(_VARIABLE, ""))
    if not handle:
        return

    def wait() -> None:
        if _k.WaitForSingleObject(handle, _INFINITE) == 0:
            from pymobiledevice3.cli.cli_common import cli_loop

            signal.raise_signal(signal.SIGINT)
            # Pętla tej biblioteki w Windows sama nie budzi się po sygnale.
            cli_loop.call_soon_threadsafe(lambda: None)

    threading.Thread(target=wait, name="stop-signal", daemon=True).start()
