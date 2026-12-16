"""Główna pętla: łączy okno, obraz, dźwięk i sterowanie."""

from __future__ import annotations

import ctypes
import logging
import os
import queue
import time
from pathlib import Path

import pygame
from av.video.reformatter import VideoReformatter

from . import instance, taskbar
from .audio import AudioClient
from .backend import Backend
from .clipboard import PhoneClipboard
from .control import Control
from .geometry import effective_rotation, fit, to_touch
from .i18n import tr
from .render import draw_notice, draw_status, to_surface
from .screenshot import Screenshots
from .settings import Settings
from .toolbar import Button, Toolbar
from .video import VideoClient
from .wheel import Wheel
from .window import PhoneWindow

log = logging.getLogger(__name__)

TITLE = "iPhone"
BACKGROUND = (12, 13, 16)
NOTICE_SECONDS = 2.5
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


class App:
    def __init__(self, log_dir: Path) -> None:
        # PerMonitorV2; gotowy exe ma to samo w manifeście, a wtedy wywołanie nic nie zmienia
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        taskbar.identify()
        pygame.init()
        self._settings_path = log_dir / "settings.json"
        self._settings = Settings.load(self._settings_path)
        self._window = PhoneWindow(TITLE, self._settings)
        self._apply_scale()
        instance.mark(self._window.handle)
        self._backend = Backend(log_dir)
        self._video = VideoClient(lambda: self._backend.endpoint, self._backend.report_picture)
        self._control = Control(lambda: self._backend.endpoint)
        self._wheel = Wheel(self._control)
        self._scaler = VideoReformatter()
        self._audio = AudioClient(lambda: self._backend.endpoint, self._settings.sound)
        self._clipboard = PhoneClipboard(lambda: self._backend.endpoint)
        self._messages: queue.SimpleQueue[str] = queue.SimpleQueue()  # komunikaty z wątków w tle
        self._screenshots = Screenshots(self._messages.put)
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
        self._resized = False
        self._shown = 0
        self._shown_sequence: object = None

    def run(self) -> None:
        for worker in (self._backend, self._video, self._audio, self._control):
            worker.start()
        clock = pygame.time.Clock()
        measured = time.monotonic()
        try:
            while self._running:
                for event in pygame.event.get():
                    self._handle(event)
                if self._pending and self._control.ready:
                    self._control.touch(self._point, True)
                    self._pending = False
                self._wheel.update()
                self._receive_clipboard()
                self._receive_messages()
                minimized = self._window.minimized
                if not minimized:
                    if self._window.scale != self._scale:
                        self._apply_scale()
                    self._fit_window()
                    self._draw()
                elapsed = time.monotonic() - measured
                if elapsed >= 1:
                    fps = f"  {self._shown / elapsed:.0f} fps" if self._live else ""
                    self._window.set_title(TITLE + fps)
                    measured, self._shown = time.monotonic(), 0
                clock.tick(20 if minimized else 120)
        finally:
            self._window.remember()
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
            draw_status(screen, self._font, status)
        else:
            screen = self._draw_frame(frame)
            self._shown += sequence != self._shown_sequence
            self._shown_sequence = sequence
        if notice:
            draw_notice(screen, self._font, notice)
        self._toolbar.draw(screen, self._live, active)
        self._window.flip()

    def _draw_frame(self, frame) -> pygame.Surface:
        rotation = effective_rotation((frame.width, frame.height), self._video.rotation)
        sideways = rotation in (90, 270)
        size = (frame.height, frame.width) if sideways else (frame.width, frame.height)
        if (size[0] > size[1]) != self._landscape:
            self._landscape = not self._landscape
            self._window.turn()
        self._rotation = rotation
        self._content = size
        screen = self._window.get_surface()
        screen.fill(BACKGROUND)
        x, y, w, h = fit(self._window.view, size)
        y += self._toolbar.height
        self._rect = x, y, w, h
        screen.blit(to_surface(self._scaler, frame, (h, w) if sideways else (w, h), rotation), (x, y))
        return screen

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
        states = {"sound": self._settings.sound, "on_top": self._settings.on_top, "fullscreen": self._window.fullscreen}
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
                self._open(self._backend.action)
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
        message = result.message
        if result.text is not None:
            try:
                pygame.scrap.put_text(result.text)
            except (pygame.error, ValueError) as exc:  # zwykle schowek trzyma akurat inny program
                log.warning("schowek Windows: %s", exc)
                message = tr("Schowek Windows jest zajęty, spróbuj ponownie")
        self._notify(message)

    def _receive_messages(self) -> None:
        while not self._messages.empty():
            self._notify(self._messages.get())

    def _open(self, address: str) -> None:
        try:
            os.startfile(address)
        except OSError as exc:  # np. Microsoft Store wyłączony przez administratora
            log.warning("nie otwarto %s: %s", address, exc)
            self._notify(tr("Windows nie pozwolił otworzyć tej aplikacji"))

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

    def _apply_scale(self) -> None:
        """Pasek i napisy w rozmiarze ustawionym w Windows dla monitora, na którym jest okno."""
        self._scale = self._window.scale
        self._font = pygame.font.SysFont("segoeui", round(16 * self._scale))
        self._toolbar = Toolbar(self._scale)
        self._window.reserve_top(self._toolbar.height)
        self._drawn = None

    def _fit_window(self) -> None:
        if self._resized:
            self._resized = False
            if self._live:
                self._window.fit_to(self._content)

    def _toggle_fullscreen(self) -> None:
        self._release_all()
        self._window.toggle_fullscreen()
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
        if frame is not None:
            self._screenshots.take(frame, self._video.rotation)
