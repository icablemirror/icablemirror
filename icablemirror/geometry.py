"""Przeliczanie współrzędnych okna na współrzędne dotyku urządzenia."""

from __future__ import annotations

HID_MAX = 65535

Rect = tuple[int, int, int, int]


def fit(window: tuple[int, int], content: tuple[int, int]) -> Rect:
    """Największy prostokąt o proporcjach `content`, wyśrodkowany w oknie."""
    scale = min(window[0] / content[0], window[1] / content[1])
    w = max(2, int(content[0] * scale) & ~1)
    h = max(2, int(content[1] * scale) & ~1)
    return (window[0] - w) // 2, (window[1] - h) // 2, w, h


def snap(window: tuple[int, int], previous: tuple[int, int], content: tuple[int, int]) -> tuple[int, int]:
    """Rozmiar okna o proporcjach `content`; decyduje bok, który użytkownik zmienił bardziej."""
    width, height = window
    if abs(width / previous[0] - 1) > abs(height / previous[1] - 1):
        return width, round(width * content[1] / content[0])
    return round(height * content[0] / content[1]), height


def effective_rotation(frame: tuple[int, int], rotation: int | None) -> int:
    """Obrót potrzebny do wyświetlenia klatki (stopnie, zgodnie z ruchem wskazówek).

    Telefon wysyła bufor pionowy i osobno podaje obrót. Gdy klatka przychodzi
    już pozioma, nie wolno obracać jej drugi raz.
    """
    if frame[0] > frame[1]:
        return 0
    return (rotation or 0) % 360


def to_touch(pos: tuple[int, int], rect: Rect, rotation: int) -> tuple[int, int]:
    """Punkt okna na (x, y) w zakresie 0..65535 w układzie nieobróconego ekranu."""
    u = (pos[0] - rect[0]) / rect[2]
    v = (pos[1] - rect[1]) / rect[3]
    if rotation == 90:
        u, v = v, 1 - u
    elif rotation == 180:
        u, v = 1 - u, 1 - v
    elif rotation == 270:
        u, v = 1 - v, u
    return _clamp(u), _clamp(v)


def _clamp(value: float) -> int:
    return max(0, min(HID_MAX, round(value * HID_MAX)))
