"""Zamiana rolki myszy na płynne przeciągnięcie palcem."""

from __future__ import annotations

import time

from .geometry import HID_MAX

STEP = 0.07 * HID_MAX  # przesunięcie na jeden ząbek rolki
IDLE = 0.09  # sekundy bez ruchu, po których palec jest podnoszony
GLIDE = 0.58  # część pozostałej drogi pokonywana w jednym kroku
LOW, HIGH = 0.08 * HID_MAX, 0.92 * HID_MAX  # z dala od krawędzi, gdzie iOS ma gesty systemowe


class Wheel:
    def __init__(self, control) -> None:
        self._control = control
        self._active = False
        self._origin = self._position = self._target = (0.0, 0.0)
        self._last = 0.0

    def scroll(self, point: tuple[int, int], delta: tuple[float, float]) -> None:
        if not self._active:
            self._active = True
            self._origin = self._position = self._target = point
            self._control.touch(point, True)
        self._target = tuple(t + d * STEP for t, d in zip(self._target, delta))
        self._last = time.monotonic()

    def update(self) -> None:
        if not self._active or not self._control.ready:
            return
        goal = tuple(max(min(LOW, o), min(max(HIGH, o), t)) for t, o in zip(self._target, self._origin))
        if max(abs(g - p) for g, p in zip(goal, self._position)) > 60:
            self._position = tuple(p + (g - p) * GLIDE for p, g in zip(self._position, goal))
            self._control.touch(self._rounded(), True)
        elif goal != self._target or time.monotonic() - self._last > IDLE:
            self.cancel()

    def cancel(self) -> None:
        if self._active:
            self._active = False
            self._control.touch(self._rounded(), False)

    def _rounded(self) -> tuple[int, int]:
        return round(self._position[0]), round(self._position[1])
