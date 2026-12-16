"""Odbiór i dekodowanie strumienia HEVC."""

from __future__ import annotations

import base64
import http.client
import json
import logging
import threading
from typing import Callable

import av
from av.codec.hwaccel import HWAccel

from .backend import Endpoint

log = logging.getLogger(__name__)

# Typy ramek /stream.bin (pymobiledevice3, screen_stream.py).
KEY, DELTA, KEY_RESET, CONFIG, ROTATION, ONLINE = range(6)


def read_exact(stream, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:
        chunk = stream.read(size - len(data))
        if not chunk:
            raise EOFError("strumień zakończony")
        data += chunk
    return bytes(data)


def read_message(stream) -> tuple[int, bytes]:
    """Ramka: 4 bajty długości (big endian), bajt typu, dane."""
    size = int.from_bytes(read_exact(stream, 4), "big")
    if size < 1:
        raise ValueError("pusta ramka strumienia")
    body = read_exact(stream, size)
    return body[0], body[1:]


class Decoder:
    """Dekoder na karcie graficznej, a gdy jest niedostępna, na jednym wątku procesora.

    Dekodowanie wielowątkowe zużywało ponad dwa razy więcej CPU, a jeden wątek wystarcza na 60 fps.
    """

    def __init__(self, description: bytes, hardware: bool = True) -> None:
        self._description = description
        self._hardware = hardware
        self.reset()

    def reset(self) -> None:
        self._codec = self._create()
        self._codec.extradata = self._description
        self._codec.thread_count = 1
        self._has_key = False

    def _create(self) -> av.CodecContext:
        if self._hardware:
            try:
                return av.CodecContext.create("hevc", "r", hwaccel=HWAccel("d3d11va", allow_software_fallback=True))
            except Exception as exc:
                log.warning("dekoder sprzętowy niedostępny: %s", exc)
                self._hardware = False
        return av.CodecContext.create("hevc", "r")

    def fail(self) -> None:
        """Po błędzie wraca do dekodera programowego, żeby nie powtarzać awarii sterownika."""
        self._hardware = False
        self.reset()

    def decode(self, kind: int, data: bytes) -> list[av.VideoFrame]:
        if kind == KEY_RESET:
            self.reset()
        if kind in (KEY, KEY_RESET):
            self._has_key = True
        return self._codec.decode(av.Packet(data)) if self._has_key else []


class VideoClient(threading.Thread):
    """Udostępnia zawsze tylko najnowszą klatkę, żeby nie budować opóźnienia."""

    def __init__(self, endpoint: Callable[[], Endpoint | None], report: Callable[[bool], None]) -> None:
        super().__init__(name="video", daemon=True)
        self._endpoint = endpoint
        self._report = report  # czy telefon nadaje; nieruchomy ekran to nadal tak
        self._halt = threading.Event()
        self._lock = threading.Lock()
        self._frame: av.VideoFrame | None = None
        self._sequence = 0
        self.rotation: int | None = None

    def latest(self) -> tuple[int, av.VideoFrame | None]:
        with self._lock:
            return self._sequence, self._frame

    def stop(self) -> None:
        self._halt.set()

    def _publish(self, frame: av.VideoFrame | None) -> None:
        with self._lock:
            self._frame = frame
            self._sequence += 1

    def run(self) -> None:
        while not self._halt.is_set():
            endpoint = self._endpoint()
            if endpoint is None:
                self._halt.wait(0.1)
                continue
            try:
                self._stream(endpoint)
            except Exception as exc:
                if not self._halt.is_set():
                    log.warning("strumień przerwany: %s: %s", type(exc).__name__, exc)
            self._lose_picture()
            self._halt.wait(0.5)

    def _stream(self, endpoint: Endpoint) -> None:
        status, body = endpoint.request("GET", "/codec")
        if status != 200:
            return  # strumień dopiero startuje
        decoder = self._configure(body)
        connection = endpoint.connect(timeout=30)
        try:
            connection.request("GET", "/stream.bin", headers=endpoint.headers)
            response = connection.getresponse()
            if response.status != 200:
                return
            log.info("strumień otwarty")
            while not self._halt.is_set():
                kind, data = read_message(response)
                if kind == CONFIG:
                    decoder = self._configure(data)
                elif kind == ROTATION:
                    self._set_rotation(json.loads(data))
                elif kind == ONLINE:
                    self._set_online(endpoint, json.loads(data))
                elif kind in (KEY, DELTA, KEY_RESET):
                    self._decode(endpoint, decoder, kind, data)
        finally:
            connection.close()

    def _decode(self, endpoint: Endpoint, decoder: Decoder, kind: int, data: bytes) -> None:
        try:
            for frame in decoder.decode(kind, data):
                self._publish(frame)
                self._report(True)
        except av.FFmpegError as exc:
            self._report(False)
            log.warning("błąd dekodowania, proszę o klatkę kluczową: %s", exc)
            decoder.fail()
            endpoint.request("POST", "/pli")

    def _lose_picture(self) -> None:
        """Zamrożony obraz wyglądałby jak działający, więc znika i widać stan połączenia."""
        self._report(False)
        self._publish(None)

    def _set_online(self, endpoint: Endpoint, info: dict) -> None:
        if info.get("online"):
            log.info("telefon znów nadaje")
            endpoint.request("POST", "/pli")  # nieruchomy ekran sam nie przysłałby nowej klatki
        else:
            log.warning("telefon przestał nadawać")
            self._lose_picture()

    def _configure(self, payload: bytes) -> Decoder:
        config = json.loads(payload)
        self._set_rotation(config.get("display"))
        return Decoder(base64.b64decode(config["description"]))

    def _set_rotation(self, info: dict | None) -> None:
        value = (info or {}).get("rotation")
        self.rotation = int(value) if isinstance(value, (int, float)) else None
