import asyncio
import io
import logging
import os
import plistlib
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pygame
from pymobiledevice3.lockdown import UsbmuxLockdownClient
from pymobiledevice3.restore import tss
from pymobiledevice3.services.amfi import AmfiService

from icablemirror import audio, backend, diagnostics, engine, failures, screenshot, signing
from icablemirror.app import App
from icablemirror.clipboard import Result, parse
from icablemirror.geometry import HID_MAX, effective_rotation, fit, snap, to_touch
from icablemirror.i18n import ENGLISH
from icablemirror.settings import Settings
from icablemirror.stopsignal import StopSignal
from icablemirror.toolbar import BUTTONS, Toolbar
from icablemirror.video import read_message
from icablemirror.wheel import Wheel


class FakeControl:
    ready = True

    def __init__(self):
        self.events = []

    def touch(self, point, down):
        self.events.append((point, down))


class GeometryTest(unittest.TestCase):
    def test_fit_centers_and_keeps_aspect(self):
        self.assertEqual(fit((1000, 1000), (500, 1000)), (250, 0, 500, 1000))

    def test_top_left_corner_for_every_rotation(self):
        rect = (10, 20, 100, 200)
        expected = {0: (0, 0), 90: (0, HID_MAX), 180: (HID_MAX, HID_MAX), 270: (HID_MAX, 0)}
        for rotation, point in expected.items():
            with self.subTest(rotation=rotation):
                self.assertEqual(to_touch((10, 20), rect, rotation), point)

    def test_points_outside_are_clamped(self):
        self.assertEqual(to_touch((-50, 999), (0, 0, 100, 100), 0), (0, HID_MAX))

    def test_landscape_frame_is_not_rotated_twice(self):
        self.assertEqual(effective_rotation((2576, 1184), 90), 0)
        self.assertEqual(effective_rotation((1184, 2576), -90), 270)


class SnapTest(unittest.TestCase):
    def test_side_changed_by_the_user_decides(self):
        self.assertEqual(snap((600, 1000), (500, 1000), (500, 1000)), (600, 1200))
        self.assertEqual(snap((500, 800), (500, 1000), (500, 1000)), (400, 800))
        self.assertEqual(snap((500, 1000), (500, 1000), (500, 1000)), (500, 1000))


class ToolbarTest(unittest.TestCase):
    def setUp(self):
        pygame.font.init()
        self.bar = Toolbar(1)

    def test_click_needs_press_and_release_on_the_same_button(self):
        first, second = (box.center for _, box in self.bar.layout(500)[:2])
        self.bar.press(first, 500)
        self.assertEqual(self.bar.release(first, 500), BUTTONS[0])
        self.bar.press(first, 500)
        self.assertIsNone(self.bar.release(second, 500))
        self.assertIsNone(self.bar.release(first, 500))

    def test_buttons_stay_inside_a_narrow_window(self):
        for width in (180, 300, 1000):
            boxes = [box for _, box in self.bar.layout(width)]
            self.assertGreaterEqual(boxes[0].left, 0)
            self.assertLessEqual(boxes[-1].right, width)


class ResilienceTest(unittest.TestCase):
    """Odmowa ze strony Windows kończy się komunikatem, a nie zamknięciem programu."""

    def test_busy_windows_clipboard(self):
        app = SimpleNamespace(_clipboard=mock.Mock(), _notify=mock.Mock())
        app._clipboard.poll.return_value = Result("skopiowano", "tekst")
        with mock.patch("pygame.scrap.put_text", side_effect=pygame.error("zajęty")), self.assertLogs("icablemirror"):
            App._receive_clipboard(app)
        app._notify.assert_called_once()
        self.assertNotEqual(app._notify.call_args[0][0], "skopiowano")

    def test_blocked_store(self):
        app = SimpleNamespace(_notify=mock.Mock())
        with mock.patch("os.startfile", side_effect=OSError("zablokowane")), self.assertLogs("icablemirror"):
            App._open(app, diagnostics.STORE_PAGE)
        app._notify.assert_called_once()

    def test_screenshot_without_write_access(self):
        notify = mock.Mock()
        with mock.patch.object(screenshot, "pictures_folder", side_effect=OSError("brak dostępu")):
            with self.assertLogs("icablemirror"):
                screenshot.Screenshots(notify)._save(mock.Mock(), 0)
        notify.assert_called_once()

    def test_png_keeps_every_pixel(self):
        surface = pygame.Surface((5, 3), depth=24)
        surface.fill((10, 200, 30))
        surface.set_at((4, 1), (250, 5, 90))
        saved = pygame.image.load(io.BytesIO(screenshot.to_png(surface)))
        self.assertEqual(pygame.image.tobytes(saved, "RGB"), pygame.image.tobytes(surface, "RGB"))

    def test_pictures_folder_comes_from_windows(self):
        self.assertTrue(screenshot.pictures_folder().is_absolute())


class FailuresTest(unittest.TestCase):
    def hint(self, output):
        return failures.explain(output, "domyślna")[1]

    def test_network_problems_are_not_called_a_lost_connection(self):
        hints = {
            self.hint("ERROR x\nssl.SSLCertVerificationError: certificate verify failed: self-signed\nOSError: koniec"),
            self.hint("requests.exceptions.ConnectionError: Max retries exceeded: [Errno 11001] getaddrinfo failed"),
            self.hint("TSSError: Apple's signing server (TSS) refused the request: not eligible"),
        }
        self.assertEqual(len(hints), 3)
        self.assertNotIn("domyślna", hints)

    def test_phone_hints_use_only_the_last_error(self):
        self.assertEqual(self.hint("INFO pairing record loaded\nOSError: inny problem"), "domyślna")
        self.assertNotEqual(self.hint("a ERROR Device is passcode protected"), "domyślna")


class PrivateLogTest(unittest.TestCase):
    def test_typed_keys_never_reach_the_log(self):
        logger, output = logging.Logger(engine.PrivateLog.LOGGER), io.StringIO()
        logger.addFilter(engine.PrivateLog())
        logger.addHandler(logging.StreamHandler(output))
        for _ in range(200):
            logger.error("queued HID dispatch failed: %s body=%r", "/key", b'{"usages": [4, 5]}')
        self.assertNotIn("usages", output.getvalue())
        self.assertEqual(len(output.getvalue().splitlines()), engine.PrivateLog.LIMIT)

    def test_filtered_logger_is_the_one_used_by_the_server(self):
        from pymobiledevice3.remote.core_device import screen_stream

        self.assertEqual(screen_stream.logger.name, engine.PrivateLog.LOGGER)


class EngineTest(unittest.TestCase):
    def test_password_is_not_in_the_command_line(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(backend.subprocess, "Popen") as popen:
            supervisor = backend.Backend(Path(folder))
            supervisor._job = mock.Mock()
            supervisor._spawn("stream", "serve-web", password="tajne")
        self.assertNotIn("tajne", " ".join(popen.call_args[0][0]))
        with mock.patch.dict(os.environ, popen.call_args[1]["env"]):
            self.assertEqual(engine.arguments(["serve-web"]), ["serve-web", "--password=tajne"])
            self.assertNotIn(engine.PASSWORD_VARIABLE, os.environ)

    def test_library_works_with_the_driver_replaced(self):
        """Gotowy program zawiera stubs zamiast pytun_pmd3, więc biblioteka musi się z nim zaimportować."""
        root = Path(__file__).parents[1]
        code = "import pymobiledevice3.remote.userspace_tunnel, pytun_pmd3; print(pytun_pmd3.__file__)"
        result = subprocess.run(
            [sys.executable, "-c", code], cwd=root, env=os.environ | {"PYTHONPATH": str(root / "stubs")},
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("stubs", result.stdout)


class SigningTest(unittest.TestCase):
    def test_phone_identifier_is_sent_to_apple_encrypted(self):
        """Pilnuje też, że aktualizacja biblioteki nie ominęła podstawionego połączenia."""
        answer = b"STATUS=0&MESSAGE=SUCCESS&REQUEST_STRING=" + plistlib.dumps({"ApImg4Ticket": b"x"})
        with (
            mock.patch.object(tss, "TSS_CONTROLLER_ACTION_URL"), mock.patch.object(tss, "requests"),
            mock.patch.object(signing.requests, "post", return_value=mock.Mock(content=answer)) as post,
        ):
            signing.secure()
            asyncio.run(tss.TSSRequest().send_receive())
        self.assertTrue(post.call_args[0][0].startswith("https://gs.apple.com/"))
        self.assertEqual(post.call_args[1]["verify"], str(signing.ROOT_CERTIFICATE))


class SettingsTest(unittest.TestCase):
    def test_round_trip_and_damaged_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            self.assertEqual(Settings.load(path), Settings())
            saved = Settings(height=900, position=(-5, 10), sound=False, on_top=True)
            saved.save(path)
            self.assertEqual(Settings.load(path), saved)
            for damaged in ("", "[]", '{"height": "x"}', '{"position": [1]}'):
                path.write_text(damaged)
                with self.assertLogs("icablemirror.settings"):
                    self.assertEqual(Settings.load(path), Settings())


class SpeakerTest(unittest.TestCase):
    def test_length_prefix_is_not_played(self):
        stream = io.BytesIO(b"\x00\x00\x00\x04abcd\x00\x00\x00\x04efgh")
        self.assertEqual([audio.read_packet(stream), audio.read_packet(stream)], [b"abcd", b"efgh"])

    def test_delay_is_limited(self):
        try:
            speaker = audio.Speaker()
        except OSError:
            self.skipTest("brak urządzenia dźwiękowego")
        self.addCleanup(speaker.close)
        for _ in range(200):
            speaker.write(bytes(audio.PACKET))
        pending = sum(header.dwBufferLength for header in speaker._queue)
        self.assertLessEqual(pending, audio.LIMIT + audio.PACKET)

    def test_delay_returns_to_normal_after_a_burst(self):
        speaker = audio.Speaker.__new__(audio.Speaker)
        speaker._queue, speaker._catching_up = audio.deque(), False
        speaker._play = lambda data: speaker._queue.append(mock.Mock(dwBufferLength=len(data), dwFlags=0))
        for _ in range(40):  # 400 ms naraz
            speaker.write(bytes(audio.PACKET))
        for _ in range(60):  # potem równo: jeden pakiet zagrany, jeden nowy
            speaker._queue.popleft()
            speaker.write(bytes(audio.PACKET))
        self.assertLessEqual(sum(h.dwBufferLength for h in speaker._queue), audio.PREBUFFER + 2 * audio.PACKET)


class StreamTest(unittest.TestCase):
    def test_message_framing(self):
        stream = io.BytesIO(b"\x00\x00\x00\x03\x01ab\x00\x00\x00\x01\x00")
        self.assertEqual(read_message(stream), (1, b"ab"))
        self.assertEqual(read_message(stream), (0, b""))
        with self.assertRaises(EOFError):
            read_message(stream)


class ClipboardTest(unittest.TestCase):
    def test_only_text_is_returned(self):
        self.assertEqual(parse('{"text": "zażółć", "image": null}'.encode()).text, "zażółć")
        self.assertIsNone(parse(b'{"text": null, "image": {"type": "png", "size": 1}}').text)
        self.assertIsNone(parse(b'{"text": null, "image": null}').text)


    def test_characters_rejected_by_windows_are_removed(self):
        self.assertEqual(parse(b'{"text": "a\\u0000b \\ud83d\\ude00 \\ud83d"}').text, "ab \U0001f600 \ufffd")


class DiagnosticsTest(unittest.TestCase):
    def check(self, service, store=False, classic=False, devices=(), driver=""):
        with mock.patch.multiple(
            diagnostics,
            service_running=lambda: service,
            store_app_installed=lambda: store,
            classic_service_installed=lambda: classic,
            connected_iphones=lambda: list(devices),
            driver_of=lambda device: driver,
            tr=lambda text: text,
        ):
            return diagnostics.diagnose()

    def test_each_cause_has_its_own_message(self):
        self.assertEqual(self.check(False).action, diagnostics.STORE_PAGE)
        self.assertEqual(self.check(False, store=True).action, diagnostics.APPLE_DEVICES)
        self.assertIn("iTunes", self.check(False, classic=True).status)
        self.assertIn("Podłącz", self.check(True).status)
        self.assertIn("sterownika", self.check(True, devices=["x"], driver="usbccgp").status)
        self.assertIn("Zaufaj", self.check(True, devices=["x"], driver="winusb").status)


class DeveloperModeTest(unittest.TestCase):
    def setUp(self):
        self.backend = backend.Backend(Path("."))
        self.addCleanup(self.backend._job.close)
        self.lockdown = mock.create_autospec(UsbmuxLockdownClient, instance=True)
        self.amfi = mock.create_autospec(AmfiService, instance=True)
        for name, value in (
            ("create_using_usbmux", mock.AsyncMock(return_value=self.lockdown)),
            ("AmfiService", lambda lockdown: self.amfi),
        ):
            patcher = mock.patch.object(backend, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_enabled_mode_changes_nothing(self):
        self.lockdown.get_developer_mode_status.return_value = True
        self.assertTrue(self.backend._developer_mode("x"))
        self.amfi.reveal_developer_mode_option_in_ui.assert_not_called()

    def test_disabled_mode_reveals_the_switch_once(self):
        self.lockdown.get_developer_mode_status.return_value = False
        self.assertFalse(self.backend._developer_mode("x"))
        self.assertFalse(self.backend._developer_mode("x"))
        self.amfi.reveal_developer_mode_option_in_ui.assert_awaited_once()
        self.amfi.enable_developer_mode.assert_not_called()

    def test_unplugged_cable_is_noticed_after_three_misses(self):
        with mock.patch.object(self.backend, "_usb_devices", side_effect=[["x"], [], ["x"], [], [], []]):
            results = []
            for _ in range(6):
                self.backend._next_check = 0
                results.append(self.backend._still_connected("x"))
        self.assertEqual(results, [True] * 5 + [False])

    def test_hint_survives_the_next_attempt(self):
        self.backend._fail("wskazówka")
        self.backend._progress("postęp")
        self.assertEqual(self.backend.status, "wskazówka")


class StopSignalTest(unittest.TestCase):
    ENGINE = """
import asyncio, sys
from unittest import mock
import pymobiledevice3.__main__ as cli
from pymobiledevice3.cli.cli_common import async_command
from icablemirror import engine

@async_command
async def serve():
    print("ready", flush=True)
    try:
        await asyncio.Event().wait()
    finally:
        await asyncio.sleep(0.1)
        print("cleaned", flush=True)

sys.argv = ["icablemirror", "--engine"]
with mock.patch.object(cli, "main", serve):
    engine.run()
"""

    def test_child_cleans_up_after_signal(self):
        stop = StopSignal()
        self.addCleanup(stop.close)
        process = subprocess.Popen(
            [sys.executable, "-c", self.ENGINE],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
            env=os.environ | stop.environment, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        self.addCleanup(process.kill)
        self.assertEqual(process.stdout.readline().strip(), "ready")
        stop.send()
        self.assertIn("cleaned", process.communicate(timeout=20)[0])


class TranslationTest(unittest.TestCase):
    def test_every_message_has_english_version(self):
        sources = "".join(p.read_text("utf-8") for p in Path(__file__).parents[1].glob("icablemirror/*.py"))
        self.assertEqual(set(re.findall(r'\btr\("(.+?)"\)', sources)), set(ENGLISH))


class WheelTest(unittest.TestCase):
    def test_every_gesture_ends_with_one_release(self):
        for delta in ((0, 1), (0, -40), (0, 40)):
            with self.subTest(delta=delta):
                control = FakeControl()
                wheel = Wheel(control)
                wheel.scroll((32768, 32768), delta)
                wheel._last -= 1
                for _ in range(200):
                    wheel.update()
                self.assertEqual([e for e in control.events if not e[1]], [control.events[-1]])
                self.assertTrue(all(0 <= y <= HID_MAX for (_, y), _ in control.events))


if __name__ == "__main__":
    unittest.main()
