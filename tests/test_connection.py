"""Cały tor połączenia na symulowanym telefonie: nadzór, proces pomocniczy, HTTP i dekoder."""

import asyncio
import logging
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from icablemirror import backend
from icablemirror.control import Control
from icablemirror.video import VideoClient

ROOT = Path(__file__).resolve().parents[1]


class ConnectionTest(unittest.TestCase):
    def start(self, *plan: str, ready_limit: float = 20, picture_limit: float = 20, grace: float = 5):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.journal = Path(folder.name, "journal.txt")
        self.devices = ["x"]
        for patcher in (
            mock.patch.multiple(
                backend, READY_LIMIT=ready_limit, PICTURE_LIMIT=picture_limit, GRACE=grace, RETRY_DELAY=0.1,
            ),
            mock.patch.object(backend.engine, "command", lambda *args: [sys.executable, "-m", "tests.fake_phone", *args]),
            mock.patch.dict(os.environ, FAKE_PLAN=",".join(plan), FAKE_JOURNAL=str(self.journal), PYTHONPATH=str(ROOT)),
            mock.patch.multiple(
                backend.Backend, _developer_mode=lambda *_: True, _mount=lambda *_: True,
                _usb_devices=lambda *_: list(self.devices),
            ),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        logging.getLogger("icablemirror").setLevel(logging.CRITICAL)
        self.addCleanup(logging.getLogger("icablemirror").setLevel, logging.NOTSET)
        self.backend = backend.Backend(Path(folder.name))
        self.video = VideoClient(lambda: self.backend.endpoint, self.backend.report_picture)
        self.backend.start()
        self.video.start()
        self.addCleanup(self.stop)

    def stop(self):
        self.video.stop()
        self.backend.stop()
        self.video.join(5)

    def wait(self, condition, what: str, timeout: float = 20):
        deadline = time.monotonic() + timeout
        while not condition():
            self.assertLess(time.monotonic(), deadline, f"nie doczekano się: {what}; {self.events()}")
            time.sleep(0.02)

    def events(self) -> list[str]:
        return self.journal.read_text("utf-8").splitlines() if self.journal.exists() else []

    def picture(self) -> bool:
        return self.video.latest()[1] is not None

    def starts(self) -> int:
        return sum(event.startswith("start ") for event in self.events())

    def test_picture_and_clean_goodbye(self):
        self.start("ok")
        self.wait(self.picture, "obraz")
        self.assertEqual((self.video.latest()[1].width, self.video.latest()[1].height), (128, 256))
        self.stop()
        self.assertEqual(self.events()[-1], "session closed")

    def test_still_screen_is_not_a_failure(self):
        self.start("still", picture_limit=1)
        self.wait(self.picture, "obraz")
        time.sleep(2.5)
        self.assertTrue(self.picture())
        self.assertEqual(self.starts(), 1)

    def test_silent_phone_is_reconnected(self):
        self.start("silent", "ok", picture_limit=1)
        self.wait(self.picture, "obraz")
        self.wait(lambda: not self.picture(), "zniknięcie zamrożonego obrazu")
        self.wait(lambda: self.starts() == 2 and self.picture(), "nowy serwer z obrazem")
        self.assertEqual(self.events()[1], "session closed")  # telefon dowiedział się o końcu starej sesji

    def test_short_silence_heals_without_restart(self):
        self.start("hiccup")
        self.wait(self.picture, "obraz")
        self.wait(lambda: not self.picture(), "przerwa")
        self.wait(self.picture, "powrót obrazu")
        self.assertEqual(self.starts(), 1)
        self.assertIn("POST /pli", self.events())

    def test_locked_phone_gets_a_hint_and_another_try(self):
        self.start("locked", "ok", picture_limit=1)
        self.wait(lambda: "Unlock" in self.backend.status or "Odblokuj" in self.backend.status, "wskazówka")
        self.wait(self.picture, "obraz po odblokowaniu")

    def test_server_that_never_answers(self):
        self.start("never-ready", "ok", ready_limit=1)
        self.wait(self.picture, "obraz z drugiej próby")
        self.assertEqual(self.starts(), 2)

    def test_dropped_stream_and_damaged_data(self):
        for scenario in ("drop", "garbage"):
            with self.subTest(scenario=scenario):
                self.start(scenario)
                self.wait(self.picture, "obraz")
                time.sleep(1.5)
                self.wait(self.picture, "powrót obrazu")
                self.assertEqual(self.starts(), 1)
                self.stop()

    def test_crash_explains_itself(self):
        self.start("crash", "crash", "ok")
        self.wait(lambda: self.starts() >= 2, "ponowienie")
        self.assertIn("iPhon", self.backend.status)
        self.wait(self.picture, "obraz")

    def test_unplugged_and_plugged_again(self):
        self.start("ok")
        self.wait(self.picture, "obraz")
        with mock.patch.object(backend, "diagnose", return_value=backend.diagnose()):
            self.devices.clear()
            self.wait(lambda: not self.picture(), "zniknięcie obrazu po odłączeniu kabla", 8)
            self.devices.append("x")
            self.wait(self.picture, "obraz po podłączeniu")

    def test_stubborn_server_does_not_block_closing(self):
        self.start("stubborn", grace=1)
        self.wait(self.picture, "obraz")
        started = time.monotonic()
        self.stop()
        self.assertLess(time.monotonic() - started, 5)
        self.assertFalse(self.backend.is_alive())


class AppleServiceTest(unittest.TestCase):
    def test_service_that_never_answers(self):
        with socket.create_server(("127.0.0.1", 0)) as silent:
            address = silent.getsockname()

            async def connect(*_args, **_kwargs):
                reader, writer = await asyncio.open_connection(*address)
                try:
                    await reader.read()
                finally:
                    writer.close()

            started = time.monotonic()
            with mock.patch.object(backend, "SERVICE_LIMIT", 0.3), mock.patch.object(backend, "list_devices", connect):
                with self.assertRaises(TimeoutError):
                    backend.Backend._usb_devices()
            self.assertLess(time.monotonic() - started, 3)


class ControlTest(unittest.TestCase):
    def test_touches_arrive_in_order(self):
        sent, done = [], threading.Event()
        control = Control(lambda: None)
        control._post = lambda path, payload: (sent.append(payload["type"]), len(sent) == 3 and done.set())
        control.start()
        self.addCleanup(control.stop)
        for down in (True, True, False):
            control.touch((1, 2), down)
        self.assertTrue(done.wait(5))
        self.assertEqual(sent, ["contact", "contact", "release"])

    def test_moves_are_limited_to_the_picture_rate(self):
        control = Control(lambda: None)
        self.assertTrue(control.ready)
        control.touch((1, 2), True)
        control._queue.get()
        self.assertFalse(control.ready)
        time.sleep(0.02)
        self.assertTrue(control.ready)


if __name__ == "__main__":
    unittest.main()
