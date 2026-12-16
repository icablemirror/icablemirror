"""Zrzuty ekranu zapisywane w tle, żeby obraz się nie zatrzymywał."""

from __future__ import annotations

import ctypes
import logging
import threading
import uuid
from datetime import datetime
from fractions import Fraction
from pathlib import Path
from typing import Callable

import av
import pygame
from av.video.frame import VideoFrame
from av.video.reformatter import VideoReformatter

from .geometry import effective_rotation
from .i18n import tr
from .render import to_surface

log = logging.getLogger(__name__)

_PICTURES = uuid.UUID("33E28130-4E1E-4676-835A-98395C3BC3BB").bytes_le
_shell = ctypes.WinDLL("shell32")
_shell.SHGetKnownFolderPath.argtypes = [
    ctypes.c_char_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.POINTER(ctypes.c_wchar_p),
]
_ole = ctypes.WinDLL("ole32")
_ole.CoTaskMemFree.argtypes = [ctypes.c_wchar_p]


def pictures_folder() -> Path:
    """Folder Obrazy według Windows: OneDrive albo użytkownik mogli go przenieść."""
    path = ctypes.c_wchar_p()
    try:
        if _shell.SHGetKnownFolderPath(_PICTURES, 0, None, ctypes.byref(path)) or not path.value:
            raise OSError("Windows nie podał folderu Obrazy")
        return Path(path.value)
    finally:
        _ole.CoTaskMemFree(path)


def to_png(surface: pygame.Surface) -> bytes:
    """Koduje PNG przez FFmpeg: pygame.image.save wstrzymuje na ten czas wszystkie wątki Pythona."""
    width, height = surface.get_size()
    encoder = av.CodecContext.create("png", "w")
    encoder.width, encoder.height = width, height
    encoder.pix_fmt, encoder.time_base = "rgb24", Fraction(1)
    image = VideoFrame(width, height, "rgb24")
    plane, pixels, row = image.planes[0], pygame.image.tobytes(surface, "RGB"), width * 3
    padding = bytes(plane.line_size - row)  # FFmpeg wyrównuje długość wiersza
    plane.update(b"".join(pixels[y * row:(y + 1) * row] + padding for y in range(height)))
    return b"".join(bytes(packet) for packet in [*encoder.encode(image), *encoder.encode(None)])


class Screenshots:
    def __init__(self, notify: Callable[[str], None]) -> None:
        self._notify = notify  # wywoływane z wątku zapisu

    def take(self, frame: VideoFrame, rotation: int | None) -> None:
        # Wątek nie jest demonem: zamknięcie programu poczeka na dokończenie pliku.
        threading.Thread(target=self._save, args=(frame, rotation), name="screenshot").start()

    def _save(self, frame: VideoFrame, rotation: int | None) -> None:
        try:
            folder = pictures_folder() / "iCableMirror"
            folder.mkdir(parents=True, exist_ok=True)
            size = (frame.width, frame.height)
            surface = to_surface(VideoReformatter(), frame, size, effective_rotation(size, rotation))
            name = datetime.now().strftime("iPhone_%Y-%m-%d_%H-%M-%S-%f")[:-3]
            (folder / f"{name}.png").write_bytes(to_png(surface))
        except (OSError, pygame.error, av.FFmpegError) as exc:
            log.warning("nie zapisano zrzutu ekranu: %s", exc)
            self._notify(tr("Nie udało się zapisać zrzutu ekranu"))
        else:
            log.info("zapisano zrzut ekranu")
            self._notify(tr("Zapisano w folderze Obrazy"))
