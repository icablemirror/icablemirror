"""Rysuje ikonę programu: icablemirror/icon.bmp, icon.ico i obrazki paczki sklepowej. Uruchamiać po zmianie znaku."""

import io
import struct
from pathlib import Path

import pygame

BLUE, WHITE, CORAL = (20, 67, 220), (255, 255, 255), (255, 106, 61)
OUT = Path(__file__).parents[1] / "icablemirror"


def draw(size: int) -> pygame.Surface:
    unit = 64  # rysunek na siatce 32x32, potem wygładzone zmniejszenie
    image = pygame.Surface((32 * unit, 32 * unit), pygame.SRCALPHA)

    def box(color, x, y, w, h, radius):
        area = [round(v * unit) for v in (x, y, w, h)]
        pygame.draw.rect(image, color, area, border_radius=round(radius * unit))

    box(BLUE, 0, 0, 32, 32, 7)
    box(WHITE, 4, 8, 22, 16, 3)
    box(BLUE, 15.5, 3.5, 13.5, 25, 4)
    box(CORAL, 17, 5, 10.5, 22, 2.8)
    return pygame.transform.smoothscale(image, (size, size))


def png(size: int) -> bytes:
    data = io.BytesIO()
    pygame.image.save(draw(size), data, "icon.png")
    return data.getvalue()


sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
images = [png(size) for size in sizes]
offset = 6 + 16 * len(images)
directory = struct.pack("<HHH", 0, 1, len(images))
for size, data in zip(sizes, images):
    directory += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
    offset += len(data)
(OUT / "icon.ico").write_bytes(directory + b"".join(images))
pygame.image.save(draw(128), OUT / "icon.bmp")  # BMP wczyta się bez SDL_image i jej kodeków

STORE = OUT.parent / "store" / "assets"
for name, size in (("StoreLogo", 50), ("Square44x44Logo", 44), ("Square150x150Logo", 150)):
    (STORE / f"{name}.png").write_bytes(png(size))
