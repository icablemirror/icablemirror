"""Schowek jednokierunkowy: tylko z iPhone'a do Windows, tylko na żądanie.

Aplikacja celowo nie ma kodu wysyłającego schowek komputera do telefonu.
"""

from __future__ import annotations

import json
import logging
import queue
import threading
from dataclasses import dataclass
from typing import Callable

from .backend import Endpoint
from .i18n import tr

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Result:
    message: str
    text: str | None = None


def _clean(text: str) -> str:
    """Usuwa znaki, których schowek Windows nie przyjmie: puste i niepełne pary surogatów."""
    return text.replace("\0", "").encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")


def parse(payload: bytes) -> Result:
    content = json.loads(payload)
    if text := content.get("text"):
        return Result(tr("Skopiowano z iPhone'a"), _clean(text))
    if content.get("image"):
        return Result(tr("Obsługiwany jest tylko tekst"))
    return Result(tr("Schowek iPhone'a jest pusty"))


class PhoneClipboard:
    """Pobiera schowek w tle, żeby wolna odpowiedź telefonu nie blokowała sterowania."""

    def __init__(self, endpoint: Callable[[], Endpoint | None]) -> None:
        self._endpoint = endpoint
        self._results: queue.Queue[Result] = queue.Queue()
        self._busy = threading.Lock()

    def request(self) -> None:
        endpoint = self._endpoint()
        if endpoint is not None and self._busy.acquire(blocking=False):
            threading.Thread(target=self._fetch, args=(endpoint,), name="clipboard", daemon=True).start()

    def poll(self) -> Result | None:
        try:
            return self._results.get_nowait()
        except queue.Empty:
            return None

    def _fetch(self, endpoint: Endpoint) -> None:
        result = Result(tr("Nie udało się pobrać schowka"))
        try:
            status, body = endpoint.request("GET", "/clipboard", timeout=30)
            if status == 200:
                result = parse(body)
            else:
                log.warning("schowek: HTTP %d", status)
        except Exception as exc:
            log.warning("schowek: %s", type(exc).__name__)
        finally:
            self._results.put(result)
            self._busy.release()
