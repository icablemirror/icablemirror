"""Symulowany serwer strumienia: osobny proces, który na życzenie psuje się tak jak prawdziwy telefon.

Kolejne uruchomienia biorą kolejne scenariusze z FAKE_PLAN, a przebieg zapisują w pliku FAKE_JOURNAL.
Scenariusze:
  ok            obraz płynie
  still         jedna klatka, potem nieruchomy ekran
  silent        po pierwszych klatkach telefon milknie na stałe
  hiccup        telefon milknie na chwilę i wraca
  locked        serwer działa, ale telefon nie zaczyna nadawać
  drop          pierwsze połączenie z obrazem zostaje zerwane
  garbage       po pierwszych klatkach przychodzą uszkodzone dane, potem znów dobre
  never-ready   serwer nie zaczyna odpowiadać
  crash         proces kończy się błędem
  stubborn      nie reaguje na prośbę o zakończenie
"""

import base64
import json
import os
import sys
import threading
import time
from fractions import Fraction
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import av

from icablemirror import engine, stopsignal

KEY, DELTA, ONLINE = 0, 1, 5


def encode() -> tuple[bytes, list[tuple[int, bytes]]]:
    """Krótki film HEVC: nagłówek dekodera i klatki, pierwsza kluczowa."""
    encoder = av.CodecContext.create("libx265", "w")
    encoder.width, encoder.height, encoder.pix_fmt, encoder.time_base = 128, 256, "yuv420p", Fraction(1, 60)
    encoder.options = {"preset": "ultrafast", "tune": "zerolatency", "x265-params": "log-level=none:keyint=30:bframes=0"}
    encoder.open()
    packets = []
    for index in range(30):
        frame = av.VideoFrame(128, 256, "yuv420p")
        for plane in frame.planes:
            plane.update(bytes([index * 8]) * plane.buffer_size)
        frame.pts = index
        packets += encoder.encode(frame)
    packets += encoder.encode(None)
    return bytes(encoder.extradata or b""), [(KEY if packet.is_keyframe else DELTA, bytes(packet)) for packet in packets]


class Phone(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    scenario = password = ""
    description, frames = b"", []
    streams = 0

    def log_message(self, *_):
        pass

    def reply(self, status: int, body: bytes = b"") -> None:
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def authorized(self) -> bool:
        expected = "Basic " + base64.b64encode(f"mirror:{self.password}".encode()).decode()
        return self.headers.get("Authorization") == expected

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        note(f"POST {self.path}")
        self.reply(200 if self.authorized() else 401)

    def do_GET(self):
        if not self.authorized():
            self.reply(401)
        elif self.path == "/codec":
            locked = self.scenario == "locked"
            config = {"codec": "hev1", "description": base64.b64encode(self.description).decode()}
            self.reply(503 if locked else 200, b"" if locked else json.dumps(config).encode())
        elif self.path == "/stream.bin":
            self.stream()
        else:
            self.reply(200)

    def send(self, kind: int, data: bytes) -> None:
        message = (len(data) + 1).to_bytes(4, "big") + bytes([kind]) + data
        self.wfile.write(f"{len(message):x}\r\n".encode() + message + b"\r\n")

    def stream(self) -> None:
        Phone.streams += 1
        self.send_response(200)
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        try:
            if self.scenario == "still":
                self.send(*self.frames[0])
                time.sleep(3600)
            self.play(10)
            if self.scenario == "drop" and Phone.streams == 1:
                self.close_connection = True
                return
            if self.scenario in ("silent", "hiccup"):
                self.send(ONLINE, b'{"online": false}')
                time.sleep(3600 if self.scenario == "silent" else 0.6)
                self.send(ONLINE, b'{"online": true}')
            if self.scenario == "garbage":
                self.send(KEY, b"\0\0\0\1\x26\1" + bytes(range(256)) * 4)
            while True:
                self.play(len(self.frames))
        except OSError:
            pass

    def play(self, count: int) -> None:
        for frame in self.frames[:count]:
            self.send(*frame)
            time.sleep(1 / 60)


def note(text: str) -> None:
    with open(os.environ["FAKE_JOURNAL"], "a", encoding="utf-8") as journal:
        journal.write(text + "\n")


def wait_for_stop() -> None:
    handle = stopsignal._k.OpenEventW(stopsignal._SYNCHRONIZE, False, os.environ[stopsignal._VARIABLE])
    stopsignal._k.WaitForSingleObject(handle, stopsignal._INFINITE)


def main() -> int:
    journal = Path(os.environ["FAKE_JOURNAL"])
    runs = journal.read_text("utf-8").count("start ") if journal.exists() else 0
    plan = os.environ["FAKE_PLAN"].split(",")
    scenario = plan[min(runs, len(plan) - 1)]
    note(f"start {scenario}")
    if scenario == "crash":
        print("2026-01-01 00:00:00 host pymobiledevice3[1] ERROR Device is passcode protected")
        return 1
    arguments = engine.arguments(sys.argv[1:])
    Phone.scenario = scenario
    Phone.password = next(a for a in arguments if a.startswith("--password=")).partition("=")[2]
    if scenario != "never-ready":
        Phone.description, Phone.frames = encode()
        server = ThreadingHTTPServer(("127.0.0.1", int(arguments[arguments.index("--http-port") + 1])), Phone)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
    if scenario == "stubborn":
        time.sleep(3600)
    wait_for_stop()
    note("session closed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
