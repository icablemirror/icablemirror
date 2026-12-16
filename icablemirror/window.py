"""Okno programu: rozmiar zgodny z obrazem telefonu, pełny ekran, zapamiętane położenie."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from pathlib import Path

import pygame

from .geometry import snap
from .settings import Settings

MINIMUM_SIZE = (180, 180)
DEFAULT_ASPECT = 1170 / 2532


class _MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD),
    ]


_user = ctypes.WinDLL("user32")
_user.MonitorFromWindow.restype = wintypes.HMONITOR
_user.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
_user.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MonitorInfo)]
_user.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
_user.MonitorFromPoint.restype = wintypes.HMONITOR
_user.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
_user.GetDpiForWindow.argtypes = _user.IsZoomed.argtypes = _user.IsIconic.argtypes = [wintypes.HWND]


def _on_screen(position: tuple[int, int], width: int) -> bool:
    """Czy środek paska tytułu trafia na podłączony monitor."""
    return bool(_user.MonitorFromPoint(wintypes.POINT(position[0] + width // 2, position[1]), 0))


def _work_area(window: int) -> wintypes.RECT:
    """Obszar monitora, na którym jest okno, bez paska zadań."""
    info = _MonitorInfo(cbSize=ctypes.sizeof(_MonitorInfo))
    nearest = 2
    _user.GetMonitorInfoW(_user.MonitorFromWindow(window, nearest), ctypes.byref(info))
    return info.rcWork


class PhoneWindow:
    """Okno, w którym nad obrazem telefonu może być zarezerwowane miejsce na pasek przycisków."""

    def __init__(self, title: str, settings: Settings) -> None:
        self._settings = settings
        desktop = pygame.display.get_desktop_sizes()[0]
        height = min(settings.height or int(desktop[1] * 0.85), int(desktop[1] * 0.95))
        size = (int(height * DEFAULT_ASPECT), height)
        position = settings.position
        if position is None or not _on_screen(position, size[0]):
            position = pygame.WINDOWPOS_CENTERED
        self._window = pygame.Window(title, size, position, resizable=True, always_on_top=settings.on_top)
        self._window.set_icon(pygame.image.load(Path(__file__).with_name("icon.bmp")))
        self._reserved = 0
        self._normal = size  # ostatni rozmiar obrazu ustalony przez program
        self.fullscreen = False

    def reserve_top(self, height: int) -> None:
        """Dokłada nad obrazem miejsce na pasek przycisków."""
        self._reserved = height
        self._window.minimum_size = MINIMUM_SIZE[0], MINIMUM_SIZE[1] + height
        if self.floating:
            self._resize(self._normal)

    @property
    def handle(self) -> int:
        return self._window.handle

    @property
    def scale(self) -> float:
        """Powiększenie ustawione w Windows, np. 1.25."""
        return _user.GetDpiForWindow(self.handle) / 96

    @property
    def size(self) -> tuple[int, int]:
        return self._window.size

    @property
    def position(self) -> tuple[int, int]:
        return self._window.position

    @property
    def view(self) -> tuple[int, int]:
        """Miejsce na obraz: okno bez paska przycisków."""
        width, height = self._window.size
        return width, max(1, height - self._reserved)

    @property
    def minimized(self) -> bool:
        return bool(_user.IsIconic(self.handle))

    @property
    def floating(self) -> bool:
        """Zwykłe okno, którego rozmiar wolno zmieniać."""
        return not (self.fullscreen or self.minimized or _user.IsZoomed(self.handle))

    @property
    def always_on_top(self) -> bool:
        return self._window.always_on_top

    @always_on_top.setter
    def always_on_top(self, value: bool) -> None:
        self._window.always_on_top = value

    def set_title(self, title: str) -> None:
        self._window.title = title

    def get_surface(self) -> pygame.Surface:
        return self._window.get_surface()

    def flip(self) -> None:
        self._window.flip()

    def turn(self) -> None:
        """Obraca okno razem z telefonem, a na pełnym ekranie zapamiętuje obrót na później."""
        turned = self._normal[::-1]
        if self.floating:
            self._resize(turned)
        else:
            self._normal = turned

    def fit_to(self, content: tuple[int, int]) -> None:
        """Po zmianie rozmiaru przez użytkownika dopasowuje okno do obrazu, żeby nie było czarnych pasów."""
        if not self.floating:
            return
        size = snap(self.view, self._normal, content)
        if size != self.view:
            self._resize(size)
        self._normal = self.view

    def toggle_fullscreen(self) -> None:
        if self.fullscreen:
            self._window.set_windowed()
            self.fullscreen = False
            if self.floating:
                self._resize(self._normal)
        else:
            self.remember()
            self._window.set_fullscreen(desktop=True)
            self.fullscreen = True

    def remember(self) -> None:
        if self.floating:
            self._settings.position = tuple(self._window.position)
            self._settings.height = max(self.view)

    def _resize(self, size: tuple[int, int]) -> None:
        """Zmienia rozmiar obrazu i pilnuje, żeby całe okno zostało na swoim monitorze."""
        area, frame = _work_area(self.handle), self._frame()
        view = self.view
        extra_w = frame.right - frame.left - view[0]  # ramka, pasek tytułu i pasek przycisków
        extra_h = frame.bottom - frame.top - view[1]
        room = area.right - area.left - extra_w, area.bottom - area.top - extra_h
        scale = min(1, room[0] / size[0], room[1] / size[1])
        width, height = self._normal = int(size[0] * scale), int(size[1] * scale)
        self._window.size = width, height + self._reserved
        frame = self._frame()
        x, y = self._window.position
        left = min(0, area.right - frame.right) or max(0, area.left - frame.left)
        up = min(0, area.bottom - frame.bottom) or max(0, area.top - frame.top)
        if left or up:
            self._window.position = x + left, y + up

    def _frame(self) -> wintypes.RECT:
        frame = wintypes.RECT()
        _user.GetWindowRect(self.handle, ctypes.byref(frame))
        return frame
