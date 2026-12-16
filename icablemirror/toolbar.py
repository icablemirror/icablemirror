"""Pasek przycisków nad obrazem telefonu.

Leży poza obrazem, bo przy górnej krawędzi iPhone'a zaczynają się gesty powiadomień i Centrum sterowania.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from .i18n import tr

HEIGHT = 40
BUTTON_WIDTH = 46
NARROW_BUTTON_WIDTH = 34
BACKGROUND = (24, 26, 32)
HOVER = (48, 52, 64)
PRESSED = (64, 70, 86)
ICON = (225, 228, 234)
DISABLED = (92, 97, 110)
ACTIVE = (120, 165, 255)
TIP = (245, 247, 252)
TIP_TEXT = (18, 20, 28)


@dataclass(frozen=True)
class Button:
    name: str
    icon: str  # znak z czcionki Segoe MDL2 Assets, obecnej w Windows 10 i 11
    label: str
    shortcut: str
    needs_phone: bool = True
    icon_on: str = ""  # wygląd i opis, gdy funkcja jest włączona
    label_on: str = ""


# Od najważniejszych: w bardzo wąskim oknie znikają przyciski z końca listy.
BUTTONS = (
    Button("home", "\ue80f", tr("Ekran główny"), "Alt+H"),
    Button("switcher", "\ue7c4", tr("Przełącznik aplikacji"), "Alt+S"),
    Button("sound", "\ue74f", tr("Włącz dźwięk"), "Alt+A", False, "\ue767", tr("Wyłącz dźwięk")),
    Button("copy", "\ue8c8", tr("Pobierz tekst ze schowka"), "Alt+C"),
    Button("screenshot", "\ue722", tr("Zrzut ekranu"), "F12"),
    Button("lock", "\ue72e", tr("Zablokuj telefon"), "Alt+P"),
    Button("on_top", "\ue718", tr("Okno zawsze na wierzchu"), "Alt+T", False, "\ue77a", tr("Odepnij okno z wierzchu")),
    Button("fullscreen", "\ue740", tr("Pełny ekran"), "F11", False, "\ue73f", tr("Zamknij pełny ekran")),
)


class Toolbar:
    def __init__(self, scale: float) -> None:
        self.height = round(HEIGHT * scale)
        self._scale = scale
        self._icons = pygame.font.SysFont("segoemdl2assets", round(16 * scale))
        self._text = pygame.font.SysFont("segoeui", round(16 * scale))
        self._hovered: Button | None = None
        self._pressed: Button | None = None

    @property
    def state(self) -> tuple:
        """Wszystko, od czego zależy wygląd poza stanem programu."""
        return self._hovered, self._pressed

    def layout(self, width: int) -> list[tuple[Button, pygame.Rect]]:
        widest, narrowest = round(BUTTON_WIDTH * self._scale), round(NARROW_BUTTON_WIDTH * self._scale)
        size = max(narrowest, min(widest, width // len(BUTTONS)))
        visible = BUTTONS[: max(1, width // size)]
        left = (width - len(visible) * size) // 2
        return [
            (button, pygame.Rect(left + index * size, 0, size, self.height))
            for index, button in enumerate(visible)
        ]

    def move(self, position: tuple[int, int] | None, width: int) -> None:
        self._hovered = self._at(position, width) if position else None

    def press(self, position: tuple[int, int], width: int) -> None:
        self._hovered = self._pressed = self._at(position, width)

    def release(self, position: tuple[int, int], width: int) -> Button | None:
        """Przycisk, który wciśnięto i puszczono w tym samym miejscu."""
        pressed, self._pressed = self._pressed, None
        return pressed if pressed and pressed == self._at(position, width) else None

    def _at(self, position: tuple[int, int], width: int) -> Button | None:
        return next((button for button, box in self.layout(width) if box.collidepoint(position)), None)

    def draw(self, screen: pygame.Surface, live: bool, active: set[str]) -> None:
        width = screen.get_width()
        screen.fill(BACKGROUND, (0, 0, width, self.height))
        margin = round(3 * self._scale)
        for button, box in self.layout(width):
            enabled, on = live or not button.needs_phone, button.name in active
            if enabled and button == self._hovered:
                color = PRESSED if button == self._pressed else HOVER
                pygame.draw.rect(screen, color, box.inflate(-2 * margin, -2 * margin), border_radius=2 * margin)
            color = DISABLED if not enabled else ACTIVE if on and button.name == "on_top" else ICON
            icon = self._icons.render(button.icon_on if on else button.icon, True, color)
            screen.blit(icon, icon.get_rect(center=box.center))
            if enabled and button == self._hovered:
                self._draw_tip(screen, button.label_on if on else button.label, button.shortcut, box)

    def _draw_tip(self, screen: pygame.Surface, label: str, shortcut: str, box: pygame.Rect) -> None:
        text = self._text.render(f"{label}  ({shortcut})", True, TIP_TEXT)
        tip = text.get_rect().inflate(round(20 * self._scale), round(12 * self._scale))
        tip.midtop = box.centerx, self.height + round(6 * self._scale)
        tip.clamp_ip(screen.get_rect())
        pygame.draw.rect(screen, TIP, tip, border_radius=round(6 * self._scale))
        screen.blit(text, text.get_rect(center=tip.center))
