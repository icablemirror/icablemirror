"""Jedno uruchomienie naraz: dwa programy przerywałyby sobie nawzajem obraz z telefonu."""

from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

_MUTEX = "Local\\iCableMirror"
_MARK = "iCableMirror.window"
_ALREADY_EXISTS = 183
_RESTORE = 9

_kernel = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel.CreateMutexW.restype = wintypes.HANDLE
_kernel.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
_kernel.CloseHandle.argtypes = [wintypes.HANDLE]
_user = ctypes.WinDLL("user32")
_EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_user.EnumWindows.argtypes = [_EnumProc, wintypes.LPARAM]
_user.GetPropW.restype = wintypes.HANDLE
_user.GetPropW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
_user.SetPropW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.HANDLE]
_user.IsIconic.argtypes = _user.SetForegroundWindow.argtypes = [wintypes.HWND]
_user.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]


def acquire(timeout: float = 20) -> bool:
    """False, gdy program już działa; jego okno jest wtedy wysuwane na wierzch.

    Program zamknięty przed chwilą nie ma już okna, ale kończy sesję na telefonie. Wtedy czekamy.
    """
    deadline = time.monotonic() + timeout
    while True:
        handle = _kernel.CreateMutexW(None, False, _MUTEX)
        if ctypes.get_last_error() != _ALREADY_EXISTS:
            return True  # uchwyt celowo zostaje otwarty do końca procesu
        _kernel.CloseHandle(handle)
        if show_existing() or time.monotonic() > deadline:
            return False
        time.sleep(0.3)


def mark(window: int) -> None:
    _user.SetPropW(window, _MARK, 1)


def show_existing() -> bool:
    found: list[int] = []

    @_EnumProc
    def visit(window: int, _: int) -> bool:
        if _user.GetPropW(window, _MARK):
            found.append(window)
        return not found

    _user.EnumWindows(visit, 0)
    if not found:
        return False
    if _user.IsIconic(found[0]):
        _user.ShowWindow(found[0], _RESTORE)
    _user.SetForegroundWindow(found[0])
    return True
