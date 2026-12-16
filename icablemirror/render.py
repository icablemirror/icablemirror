"""Rysowanie obrazu telefonu i komunikatów."""

from __future__ import annotations

import pygame
from av.video.frame import VideoFrame
from av.video.reformatter import VideoReformatter

TEXT = (225, 228, 234)
NOTICE = (20, 67, 220)
NOTICE_TEXT = (255, 255, 255)


def to_surface(scaler: VideoReformatter, frame: VideoFrame, size: tuple[int, int], rotation: int) -> pygame.Surface:
    """Klatka wideo jako powierzchnia; `size` dotyczy obrazu przed obrotem.

    Wspólny `scaler` zachowuje przygotowane filtry między klatkami.
    """
    image = scaler.reformat(frame, *size, format="rgb24", interpolation="BILINEAR", threads=1)
    plane = image.planes[0]
    surface = pygame.image.frombuffer(bytes(plane), size, "RGB", plane.line_size)
    return pygame.transform.rotate(surface, -rotation) if rotation else surface


def draw_notice(screen: pygame.Surface, font: pygame.font.Font, text: str) -> None:
    """Krótki komunikat u dołu okna."""
    label = font.render(text, True, NOTICE_TEXT)
    width, height = screen.get_size()
    line = font.get_linesize()
    box = label.get_rect(center=(width // 2, height - round(2.6 * line))).inflate(round(1.35 * line), round(0.75 * line))
    pygame.draw.rect(screen, NOTICE, box, border_radius=box.height // 2)
    screen.blit(label, label.get_rect(center=box.center))


def draw_status(screen: pygame.Surface, font: pygame.font.Font, text: str) -> None:
    """Stan połączenia na środku okna, łamany na wiersze."""
    width, height = screen.get_size()
    lines = [""]
    for word in text.split():
        candidate = f"{lines[-1]} {word}".strip()
        if lines[-1] and font.size(candidate)[0] > width * 0.85:
            lines.append(word)
        else:
            lines[-1] = candidate
    spacing = font.get_linesize()
    top = (height - len(lines) * spacing) // 2
    for index, line in enumerate(lines):
        label = font.render(line, True, TEXT)
        screen.blit(label, ((width - label.get_width()) // 2, top + index * spacing))
