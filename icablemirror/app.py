"""Okno aplikacji."""

from __future__ import annotations

import ctypes
import logging
import os
import time
from ctypes import wintypes
from pathlib import Path

import pygame
from av.video.reformatter import VideoReformatter

from . import instance
from .audio import AudioClient
from .backend import Backend
from .clipboard import PhoneClipboard
from .control import Control
from .geometry import effective_rotation, fit, snap, to_touch
from .i18n import tr
from .settings import Settings
from .toolbar import Button, Toolbar
from .video import VideoClient
from .wheel import Wheel

log = logging.getLogger(__name__)

TITLE = "iPhone"
BACKGROUND = (12, 13, 16)
TEXT = (225, 228, 234)
NOTICE = (20, 67, 220)
NOTICE_SECONDS = 2.5
MINIMUM_SIZE = (180, 180)
DEFAULT_ASPECT = 1170 / 2532
HID_KEYS = range(4, 232)  # kody klawiszy SDL są zgodne z USB HID
LEFT_CTRL, LEFT_ALT, RIGHT_ALT = 224, 226, 230
BUTTON_SHORTCUTS = {
    pygame.K_h: "home",
    pygame.K_p: "lock",
    pygame.K_m: "mute",
    pygame.K_i: "siri",
    pygame.K_UP: "volume-up",
    pygame.K_DOWN: "volume-down",
}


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


def on_screen(position: tuple[int, int], width: int) -> bool:
    """Czy środek paska tytułu trafia na podłączony monitor."""
    return bool(_user.MonitorFromPoint(wintypes.POINT(position[0] + width // 2, position[1]), 0))


def work_area(window: int) -> wintypes.RECT:
    """Obszar monitora, na którym jest okno, bez paska zadań."""
    info = _MonitorInfo(cbSize=ctypes.sizeof(_MonitorInfo))
    nearest = 2
    _user.GetMonitorInfoW(_user.MonitorFromWindow(window, nearest), ctypes.byref(info))
    return info.rcWork


def to_surface(scaler: VideoReformatter, frame, size: tuple[int, int], rotation: int) -> pygame.Surface:
    """Klatka wideo jako powierzchnia; `size` dotyczy obrazu przed obrotem.

    Wspólny `scaler` zachowuje przygotowane filtry między klatkami.
    """
    image = scaler.reformat(frame, *size, format="rgb24", interpolation="BILINEAR", threads=1)
    plane = image.planes[0]
    surface = pygame.image.frombuffer(bytes(plane), size, "RGB", plane.line_size)
    return pygame.transform.rotate(surface, -rotation) if rotation else surface


class App:
    def __init__(self, log_dir: Path) -> None:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("iCableMirror")
        pygame.init()
        self._settings_path = log_dir / "settings.json"
        self._settings = Settings.load(self._settings_path)
        self._window = self._open_window()
        self._toolbar = Toolbar(_user.GetDpiForWindow(self._window.handle) / 96)
        self._window.minimum_size = MINIMUM_SIZE[0], MINIMUM_SIZE[1] + self._toolbar.height
        instance.mark(self._window.handle)
        self._font = pygame.font.SysFont("segoeui", 20)
        self._backend = Backend(log_dir)
        self._video = VideoClient(lambda: self._backend.endpoint)
        self._control = Control(lambda: self._backend.endpoint)
        self._wheel = Wheel(self._control)
        self._scaler = VideoReformatter()
        self._audio = AudioClient(lambda: self._backend.endpoint, self._settings.sound)
        self._clipboard = PhoneClipboard(lambda: self._backend.endpoint)
        self._notice = ""
        self._notice_until = 0.0
        self._running = True
        self._rect = (0, 0, 1, 1)
        self._rotation = 0
        self._landscape = False
        self._content = (1170, 2532)
        self._live = False
        self._drawn: object = None
        self._touching = False
        self._point = (0, 0)
        self._pending = False
        self._held: set[int] = set()
        self._fullscreen = False
        self._resized = False
        self._shown = 0
        self._shown_sequence: object = None
        self._normal_size = self._window.size  # ostatni rozmiar obrazu ustalony przez program
        self._resize(self._normal_size)  # okno otwarto bez miejsca na pasek

    def _open_window(self) -> pygame.Window:
        desktop = pygame.display.get_desktop_sizes()[0]
        height = min(self._settings.height or int(desktop[1] * 0.85), int(desktop[1] * 0.95))
        size = (int(height * DEFAULT_ASPECT), height)
        position = self._settings.position
        if position is None or not on_screen(position, size[0]):
            position = pygame.WINDOWPOS_CENTERED
        window = pygame.Window(TITLE, size, position, resizable=True, always_on_top=self._settings.on_top)
        window.set_icon(pygame.image.load(Path(__file__).with_name("icon.png")))
        return window

    def run(self) -> None:
        for worker in (self._backend, self._video, self._audio, self._control):
            worker.start()
        clock = pygame.time.Clock()
        measured = time.monotonic()
        try:
            while self._running:
                for event in pygame.event.get():
                    self._handle(event)
                if self._pending and self._control.idle:
                    self._control.touch(self._point, True)
                    self._pending = False
                self._wheel.update()
                self._receive_clipboard()
                minimized = self._minimized
                if not minimized:
                    self._fit_window()
                    self._draw()
                elapsed = time.monotonic() - measured
                if elapsed >= 1:
                    fps = f"  {self._shown / elapsed:.0f} fps" if self._live else ""
                    self._window.title = TITLE + fps
                    measured, self._shown = time.monotonic(), 0
                clock.tick(20 if minimized else 120)
        finally:
            self._remember_window()
            self._settings.save(self._settings_path)
            self._release_all()
            self._control.stop()
            self._control.join(2)
            self._video.stop()
            self._audio.stop()
            pygame.quit()  # okno znika od razu, telefon kończy sesję w tle
            self._backend.stop()

    # Rysowanie

    def _draw(self) -> None:
        sequence, frame = self._video.latest()
        status = self._backend.status
        notice = self._notice if time.monotonic() < self._notice_until else ""
        active = self._active_buttons
        state = (
            sequence, self._window.size, self._video.rotation, None if frame else status, notice,
            self._toolbar.state, active,
        )
        if state == self._drawn:
            return
        self._drawn = state
        self._live = frame is not None
        screen = self._window.get_surface()
        screen.fill(BACKGROUND)
        if frame is None:
            self._draw_status(screen, status)
        else:
            screen = self._draw_frame(frame)
            self._shown += sequence != self._shown_sequence
            self._shown_sequence = sequence
        if notice:
            self._draw_notice(screen, notice)
        self._toolbar.draw(screen, self._live, active)
        self._window.flip()

    def _draw_frame(self, frame) -> pygame.Surface:
        rotation = effective_rotation((frame.width, frame.height), self._video.rotation)
        sideways = rotation in (90, 270)
        size = (frame.height, frame.width) if sideways else (frame.width, frame.height)
        if (size[0] > size[1]) != self._landscape:
            self._landscape = not self._landscape
            self._turn_window()
        self._rotation = rotation
        self._content = size
        screen = self._window.get_surface()
        screen.fill(BACKGROUND)
        x, y, w, h = fit(self._view, size)
        y += self._toolbar.height
        self._rect = x, y, w, h
        screen.blit(to_surface(self._scaler, frame, (h, w) if sideways else (w, h), rotation), (x, y))
        return screen

    def _draw_notice(self, screen: pygame.Surface, text: str) -> None:
        label = self._font.render(text, True, (255, 255, 255))
        width, height = screen.get_size()
        box = label.get_rect(center=(width // 2, height - 70)).inflate(36, 20)
        pygame.draw.rect(screen, NOTICE, box, border_radius=box.height // 2)
        screen.blit(label, label.get_rect(center=box.center))

    def _draw_status(self, screen: pygame.Surface, text: str) -> None:
        width, height = screen.get_size()
        lines = [""]
        for word in text.split():
            candidate = f"{lines[-1]} {word}".strip()
            if lines[-1] and self._font.size(candidate)[0] > width * 0.85:
                lines.append(word)
            else:
                lines[-1] = candidate
        spacing = self._font.get_linesize()
        top = (height - len(lines) * spacing) // 2
        for index, line in enumerate(lines):
            label = self._font.render(line, True, TEXT)
            screen.blit(label, ((width - label.get_width()) // 2, top + index * spacing))

    # Wejście

    def _handle(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self._running = False
        elif event.type == pygame.WINDOWRESIZED:
            self._resized = True
        elif event.type == pygame.WINDOWFOCUSLOST:
            self._release_all()
        elif event.type == pygame.WINDOWLEAVE:
            self._toolbar.move(None, 0)
        elif event.type == pygame.KEYDOWN:
            self._key_down(event)
        elif event.type == pygame.KEYUP:
            if event.scancode in self._held:
                self._held.discard(event.scancode)
                self._send_keys()
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._release_touch()
            if button := self._toolbar.release(event.pos, self._window.size[0]):
                self._click(button)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.pos[1] < self._toolbar.height:
            if event.button == 1:
                self._toolbar.press(event.pos, self._window.size[0])
        else:
            if event.type == pygame.MOUSEMOTION:
                self._toolbar.move(None if self._touching else event.pos, self._window.size[0])
            if self._live:
                self._handle_pointer(event)

    @property
    def _active_buttons(self) -> set[str]:
        states = {"sound": self._settings.sound, "on_top": self._settings.on_top, "fullscreen": self._fullscreen}
        return {name for name, on in states.items() if on}

    def _click(self, button: Button) -> None:
        if button.needs_phone and not self._live:
            return
        {
            "home": lambda: self._control.button("home"),
            "switcher": lambda: self._control.app_switcher(self._rotation),
            "sound": self._toggle_sound,
            "copy": self._clipboard.request,
            "screenshot": self._screenshot,
            "lock": lambda: self._control.button("lock"),
            "on_top": self._toggle_on_top,
            "fullscreen": self._toggle_fullscreen,
        }[button.name]()

    def _handle_pointer(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1 and pygame.Rect(self._rect).collidepoint(event.pos):
                self._wheel.cancel()
                self._touching = True
                self._point = to_touch(event.pos, self._rect, self._rotation)
                self._control.touch(self._point, True)
            elif event.button == 2:
                self._control.app_switcher(self._rotation)
            elif event.button == 3:
                self._control.button("home")
        elif event.type == pygame.MOUSEMOTION and self._touching:
            # Ruch jest scalany: wysyłana jest tylko najnowsza pozycja.
            self._point = to_touch(event.pos, self._rect, self._rotation)
            self._pending = True
        elif event.type == pygame.MOUSEWHEEL and not self._touching:
            self._scroll(event)

    def _scroll(self, event: pygame.event.Event) -> None:
        position = pygame.mouse.get_pos()
        if not pygame.Rect(self._rect).collidepoint(position):
            return
        dx, dy = -event.precise_x, event.precise_y
        delta = {0: (dx, dy), 90: (dy, -dx), 180: (-dx, -dy), 270: (-dy, dx)}[self._rotation]
        self._wheel.scroll(to_touch(position, self._rect, self._rotation), delta)

    def _key_down(self, event: pygame.event.Event) -> None:
        if event.key == pygame.K_F12:
            self._screenshot()
        elif event.key == pygame.K_F11:
            self._toggle_fullscreen()
        elif event.scancode == LEFT_ALT:
            return  # lewy Alt to modyfikator skrótów, prawy trafia do iPhone'a
        elif event.mod & pygame.KMOD_LALT:
            self._shortcut(event.key)
        elif not self._live:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self._backend.action:
                os.startfile(self._backend.action)
        elif event.scancode in HID_KEYS:
            self._held.add(event.scancode)
            self._send_keys()

    def _shortcut(self, key: int) -> None:
        if key in BUTTON_SHORTCUTS:
            self._control.button(BUTTON_SHORTCUTS[key])
        elif key == pygame.K_s:
            self._control.app_switcher(self._rotation)
        elif key == pygame.K_c:
            self._clipboard.request()
        elif key == pygame.K_f:
            self._toggle_fullscreen()
        elif key == pygame.K_a:
            self._toggle_sound()
        elif key == pygame.K_t:
            self._toggle_on_top()
        elif key in (pygame.K_q, pygame.K_F4):
            self._running = False

    def _receive_clipboard(self) -> None:
        if (result := self._clipboard.poll()) is None:
            return
        if result.text is not None:
            pygame.scrap.put_text(result.text)
        self._notify(result.message)

    def _send_keys(self) -> None:
        usages = set(self._held)
        if RIGHT_ALT in usages:
            usages.discard(LEFT_CTRL)  # Windows dokleja lewy Ctrl do AltGr
        self._control.keys(usages)

    def _release_touch(self) -> None:
        if self._touching:
            self._touching = self._pending = False
            self._control.touch(self._point, False)

    def _release_all(self) -> None:
        self._release_touch()
        self._wheel.cancel()
        if self._held:
            self._held.clear()
            self._send_keys()

    # Okno

    @property
    def _minimized(self) -> bool:
        return bool(_user.IsIconic(self._window.handle))

    @property
    def _view(self) -> tuple[int, int]:
        """Miejsce na obraz: okno bez paska przycisków."""
        width, height = self._window.size
        return width, max(1, height - self._toolbar.height)

    @property
    def _floating(self) -> bool:
        """Zwykłe okno, którego rozmiar wolno zmieniać."""
        return not (self._fullscreen or self._minimized or _user.IsZoomed(self._window.handle))

    def _resize(self, size: tuple[int, int]) -> None:
        """Zmienia rozmiar obrazu i pilnuje, żeby całe okno zostało na swoim monitorze."""
        area, frame = work_area(self._window.handle), wintypes.RECT()
        _user.GetWindowRect(self._window.handle, ctypes.byref(frame))
        view = self._view
        extra_w = frame.right - frame.left - view[0]  # ramka, pasek tytułu i pasek przycisków
        extra_h = frame.bottom - frame.top - view[1]
        room = area.right - area.left - extra_w, area.bottom - area.top - extra_h
        scale = min(1, room[0] / size[0], room[1] / size[1])
        width, height = self._normal_size = int(size[0] * scale), int(size[1] * scale)
        self._window.size = width, height + self._toolbar.height
        _user.GetWindowRect(self._window.handle, ctypes.byref(frame))
        x, y = self._window.position
        left = min(0, area.right - frame.right) or max(0, area.left - frame.left)
        up = min(0, area.bottom - frame.bottom) or max(0, area.top - frame.top)
        if left or up:
            self._window.position = x + left, y + up

    def _turn_window(self) -> None:
        """Obraca okno razem z telefonem, a na pełnym ekranie zapamiętuje obrót na później."""
        turned = self._normal_size[::-1]
        if self._floating:
            self._resize(turned)
        else:
            self._normal_size = turned

    def _fit_window(self) -> None:
        """Po zmianie rozmiaru przez użytkownika dopasowuje okno do obrazu, żeby nie było czarnych pasów."""
        if not self._resized:
            return
        self._resized = False
        if self._live and self._floating:
            size = snap(self._view, self._normal_size, self._content)
            if size != self._view:
                self._resize(size)
            self._normal_size = self._view

    def _remember_window(self) -> None:
        if self._floating:
            self._settings.position = tuple(self._window.position)
            self._settings.height = max(self._view)

    def _toggle_fullscreen(self) -> None:
        self._release_all()
        if self._fullscreen:
            self._window.set_windowed()
            self._fullscreen = False
            if self._floating:
                self._resize(self._normal_size)
        else:
            self._remember_window()
            self._window.set_fullscreen(desktop=True)
            self._fullscreen = True
        self._drawn = None

    def _toggle_on_top(self) -> None:
        self._settings.on_top = self._window.always_on_top = not self._settings.on_top
        self._notify(tr("Okno zawsze na wierzchu") if self._settings.on_top else tr("Okno nie jest już na wierzchu"))

    def _toggle_sound(self) -> None:
        self._settings.sound = self._audio.enabled = not self._settings.sound
        self._notify(tr("Dźwięk włączony") if self._settings.sound else tr("Dźwięk wyłączony"))

    def _notify(self, text: str) -> None:
        self._notice, self._notice_until = text, time.monotonic() + NOTICE_SECONDS

    def _screenshot(self) -> None:
        _, frame = self._video.latest()
        if frame is None:
            return
        folder = Path(os.environ["USERPROFILE"]) / "Pictures" / "iCableMirror"
        folder.mkdir(parents=True, exist_ok=True)
        size = (frame.width, frame.height)
        surface = to_surface(VideoReformatter(), frame, size, effective_rotation(size, self._video.rotation))
        pygame.image.save(surface, folder / time.strftime("iPhone_%Y-%m-%d_%H-%M-%S.png"))
        log.info("zapisano zrzut ekranu")
        self._notify(tr("Zapisano w folderze Obrazy"))
