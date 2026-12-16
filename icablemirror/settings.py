"""Ustawienia zapamiętywane między uruchomieniami."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path

log = logging.getLogger(__name__)


@dataclass
class Settings:
    height: int | None = None  # wysokość okna przy telefonie w pionie
    position: tuple[int, int] | None = None
    sound: bool = True
    on_top: bool = False

    @classmethod
    def load(cls, path: Path) -> Settings:
        try:
            data = json.loads(path.read_text("utf-8"))
            x_y = data.get("position")
            return cls(
                height=int(data["height"]) if data.get("height") else None,
                position=(int(x_y[0]), int(x_y[1])) if x_y else None,
                sound=bool(data.get("sound", True)),
                on_top=bool(data.get("on_top", False)),
            )
        except FileNotFoundError:
            return cls()
        except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
            log.warning("pominięto uszkodzone ustawienia: %s", exc)
            return cls()

    def save(self, path: Path) -> None:
        try:
            path.write_text(json.dumps(asdict(self)), "utf-8")
        except OSError as exc:
            log.warning("nie zapisano ustawień: %s", exc)
