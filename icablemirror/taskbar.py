"""Tożsamość programu na pasku zadań Windows."""

from __future__ import annotations

import ctypes

_NO_PACKAGE = 15700  # APPMODEL_ERROR_NO_PACKAGE
_APP_ID = "iCableMirror"


def packaged() -> bool:
    """Czy program działa z paczki MSIX, np. z Microsoft Store."""
    length = ctypes.c_uint32(0)
    return ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(length), None) != _NO_PACKAGE


def identify() -> None:
    """Łączy okno z ikoną programu. Paczka MSIX ma własną tożsamość, a obca zepsułaby przypinanie do paska."""
    if not packaged():
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(_APP_ID)
