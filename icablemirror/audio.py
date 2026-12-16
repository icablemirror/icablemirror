"""Odtwarzanie dźwięku iPhone'a przez domyślne urządzenie Windows."""

from __future__ import annotations

import ctypes
import logging
import threading
import time
from collections import deque
from ctypes import wintypes
from typing import Callable

from .backend import Endpoint
from .video import read_exact

log = logging.getLogger(__name__)

# Format /audio.bin (pymobiledevice3): 4 bajty długości (big endian), potem próbki s16le, 48 kHz, stereo.
RATE, CHANNELS, SAMPLE_BYTES = 48_000, 2, 2
FRAME_BYTES = CHANNELS * SAMPLE_BYTES
PACKET = RATE // 100 * FRAME_BYTES  # 10 ms
PREBUFFER = 8 * PACKET  # zapas na nierówny napływ pakietów
LIMIT = 20 * PACKET  # powyżej dźwięk odstawałby od obrazu, więc nadmiar jest pomijany

_WAVE_MAPPER = 0xFFFFFFFF
_HEADER_DONE = 1


class _Format(ctypes.Structure):
    _fields_ = [
        ("wFormatTag", wintypes.WORD),
        ("nChannels", wintypes.WORD),
        ("nSamplesPerSec", wintypes.DWORD),
        ("nAvgBytesPerSec", wintypes.DWORD),
        ("nBlockAlign", wintypes.WORD),
        ("wBitsPerSample", wintypes.WORD),
        ("cbSize", wintypes.WORD),
    ]


class _Header(ctypes.Structure):
    _fields_ = [
        ("lpData", ctypes.c_char_p),
        ("dwBufferLength", wintypes.DWORD),
        ("dwBytesRecorded", wintypes.DWORD),
        ("dwUser", ctypes.c_size_t),
        ("dwFlags", wintypes.DWORD),
        ("dwLoops", wintypes.DWORD),
        ("lpNext", ctypes.c_void_p),
        ("reserved", ctypes.c_size_t),
    ]


_winmm = ctypes.WinDLL("winmm")
_winmm.waveOutOpen.argtypes = [
    ctypes.POINTER(wintypes.HANDLE), wintypes.UINT, ctypes.POINTER(_Format), ctypes.c_size_t, ctypes.c_size_t,
    wintypes.DWORD,
]
for _name in ("waveOutPrepareHeader", "waveOutWrite", "waveOutUnprepareHeader"):
    getattr(_winmm, _name).argtypes = [wintypes.HANDLE, ctypes.POINTER(_Header), wintypes.UINT]
_winmm.waveOutReset.argtypes = _winmm.waveOutClose.argtypes = [wintypes.HANDLE]


def read_packet(stream) -> bytes:
    return read_exact(stream, int.from_bytes(read_exact(stream, 4), "big"))


def _check(result: int) -> None:
    if result:
        raise OSError(f"urządzenie dźwiękowe: błąd {result}")


class Speaker:
    """Kolejka próbek odtwarzanych przez system bez blokowania wątku."""

    def __init__(self) -> None:
        wave = _Format(1, CHANNELS, RATE, RATE * FRAME_BYTES, FRAME_BYTES, SAMPLE_BYTES * 8, 0)
        self._handle = wintypes.HANDLE()
        self._queue: deque[_Header] = deque()
        self._catching_up = False
        _check(_winmm.waveOutOpen(ctypes.byref(self._handle), _WAVE_MAPPER, ctypes.byref(wave), 0, 0, 0))

    def write(self, data: bytes) -> None:
        while self._queue and self._queue[0].dwFlags & _HEADER_DONE:
            self._release(self._queue.popleft())
        pending = sum(header.dwBufferLength for header in self._queue)
        # Po zacięciu nadmiar jest pomijany aż do zwykłego zapasu, inaczej opóźnienie zostałoby na stałe.
        self._catching_up = pending > (PREBUFFER if self._catching_up else LIMIT)
        if self._catching_up:
            return
        if not pending:
            self._play(bytes(PREBUFFER))
        self._play(data)

    def _play(self, data: bytes) -> None:
        header = _Header(lpData=data, dwBufferLength=len(data))  # ctypes trzyma `data` razem z nagłówkiem
        _check(_winmm.waveOutPrepareHeader(self._handle, ctypes.byref(header), ctypes.sizeof(header)))
        self._queue.append(header)
        _check(_winmm.waveOutWrite(self._handle, ctypes.byref(header), ctypes.sizeof(header)))

    def _release(self, header: _Header) -> None:
        _winmm.waveOutUnprepareHeader(self._handle, ctypes.byref(header), ctypes.sizeof(header))

    def close(self) -> None:
        _winmm.waveOutReset(self._handle)
        while self._queue:
            self._release(self._queue.popleft())
        _winmm.waveOutClose(self._handle)


class AudioClient(threading.Thread):
    def __init__(self, endpoint: Callable[[], Endpoint | None], enabled: bool) -> None:
        super().__init__(name="audio", daemon=True)
        self.enabled = enabled
        self._endpoint = endpoint
        self._halt = threading.Event()

    def stop(self) -> None:
        self._halt.set()

    def run(self) -> None:
        while not self._halt.wait(0.3):
            endpoint = self._endpoint()
            if endpoint is None or not self.enabled:
                continue
            try:
                self._play(endpoint)
            except TimeoutError:
                continue  # telefon milczy; nowe połączenie korzysta z tej samej sesji dźwięku
            except Exception as exc:
                if not self._halt.is_set() and self._endpoint() is endpoint:
                    log.warning("dźwięk przerwany: %s: %s", type(exc).__name__, exc)
                self._halt.wait(2)

    def _play(self, endpoint: Endpoint) -> None:
        connection = endpoint.connect(timeout=30)
        speaker = None
        try:
            connection.request("GET", "/audio.bin", headers=endpoint.headers)
            response = connection.getresponse()
            if response.status != 200:
                raise OSError(f"HTTP {response.status}")
            log.info("dźwięk podłączony")
            audible = None
            silent_since = time.monotonic()
            while self.enabled and not self._halt.is_set():
                data = read_packet(response)
                # Do diagnozy: niektóre aplikacje blokują przechwytywanie i telefon wysyła samą ciszę.
                if any(data):
                    silent_since = time.monotonic()
                    if not audible:
                        audible = True
                        log.info("z telefonu przychodzi dźwięk")
                elif audible is not False and time.monotonic() - silent_since > 5:
                    audible = False
                    log.info("z telefonu przychodzi cisza")
                speaker = speaker or Speaker()
                speaker.write(data)
        finally:
            connection.close()
            if speaker:
                speaker.close()
