"""Wysyłanie dotyku, klawiszy i przycisków: w kolejności i poza wątkiem okna."""

from __future__ import annotations

import http.client
import json
import logging
import queue
import threading
import time
from typing import Callable

from .backend import Endpoint
from .geometry import to_touch

log = logging.getLogger(__name__)


MOVE_INTERVAL = 1 / 60  # częstsze ruchy telefon tylko by kolejkował, a obraz i tak ma 60 klatek


class Control(threading.Thread):
    def __init__(self, endpoint: Callable[[], Endpoint | None]) -> None:
        super().__init__(name="control", daemon=True)
        self._endpoint = endpoint
        self._queue: queue.Queue[Callable[[], None] | None] = queue.Queue()
        self._connection: http.client.HTTPConnection | None = None
        self._connected_to: Endpoint | None = None
        self._last_touch = 0.0  # perf_counter, bo time.monotonic ma w Windows skok 16 ms

    @property
    def ready(self) -> bool:
        """Czy można wysłać kolejny ruch palca."""
        return self._queue.empty() and time.perf_counter() - self._last_touch >= MOVE_INTERVAL

    def stop(self) -> None:
        self._queue.put(None)

    def touch(self, point: tuple[int, int], down: bool) -> None:
        self._last_touch = time.perf_counter()
        self._queue.put(lambda: self._touch(point, down))

    def keys(self, usages: set[int]) -> None:
        payload = {"usages": sorted(usages)}
        self._queue.put(lambda: self._post("/key", payload))

    def button(self, name: str) -> None:
        self._queue.put(lambda: self._post("/button", {"name": name, "state": "press"}))

    def app_switcher(self, rotation: int) -> None:
        """Przeciągnięcie od dolnej krawędzi widocznego obrazu z zatrzymaniem."""

        def action() -> None:
            start, end, steps = 0.996, 0.61, 12
            for i in range(steps + 1):
                point = to_touch((0.5, start + (end - start) * i / steps), (0, 0, 1, 1), rotation)
                self._touch(point, True)
                time.sleep(0.016)
            time.sleep(0.45)
            self._touch(point, False)

        self._queue.put(action)

    def _touch(self, point: tuple[int, int], down: bool) -> None:
        self._post("/touch", {"type": "contact" if down else "release", "x": point[0], "y": point[1]})

    def run(self) -> None:
        while (action := self._queue.get()) is not None:
            try:
                action()
            except Exception:
                log.exception("błąd sterowania")
        self._disconnect()

    def _disconnect(self) -> None:
        if self._connection:
            self._connection.close()
        self._connection = None

    def _post(self, path: str, payload: dict) -> bool:
        endpoint = self._endpoint()
        if endpoint is None:
            return False
        if endpoint != self._connected_to:
            self._disconnect()
            self._connected_to = endpoint
        headers = endpoint.headers | {"Content-Type": "application/json"}
        error: Exception | None = None
        for _ in range(2):  # serwer mógł zamknąć bezczynne połączenie
            try:
                self._connection = self._connection or endpoint.connect()
                self._connection.request("POST", path, json.dumps(payload), headers)
                response = self._connection.getresponse()
                response.read()
                if response.will_close:
                    self._disconnect()
                if response.status != 200:
                    log.warning("%s: HTTP %d", path, response.status)
                return response.status == 200
            except (OSError, http.client.HTTPException) as exc:
                error = exc
                self._disconnect()
        log.warning("%s: %s", path, error)
        return False
