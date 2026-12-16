"""Nadzór nad połączeniem: wykrycie telefonu, obraz deweloperski, serwer strumienia."""

from __future__ import annotations

import asyncio
import base64
import http.client
import logging
import os
import secrets
import socket
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from pymobiledevice3.lockdown import create_using_usbmux
from pymobiledevice3.services.amfi import AmfiService
from pymobiledevice3.usbmux import list_devices

from . import engine
from .diagnostics import diagnose
from .failures import DEVELOPER_MODE_OFF, explain
from .i18n import tr
from .stopsignal import StopSignal
from .winjob import Job

log = logging.getLogger(__name__)

GRACE = 12  # sekundy na zakończenie sesji na telefonie, zanim proces zostanie ucięty
READY_LIMIT = 60  # sekundy na uruchomienie serwera strumienia
PICTURE_LIMIT = 40  # sekundy bez obrazu; serwer w tym czasie sam dwa razy ponawia sesję
RETRY_DELAY = 3
SERVICE_LIMIT = 3  # sekundy na odpowiedź usługi Apple
ENGINE_ENVIRONMENT = {
    "PYTHONIOENCODING": "utf-8",
    "NO_COLOR": "1",
    "PYMOBILEDEVICE3_DEFAULT_FALLBACK": "userspace",  # tunel bez sterownika i bez uprawnień administratora
}


@dataclass(frozen=True)
class Endpoint:
    port: int
    password: str = field(repr=False)

    @property
    def headers(self) -> dict[str, str]:
        token = base64.b64encode(f"mirror:{self.password}".encode()).decode()
        return {"Authorization": f"Basic {token}"}

    def connect(self, timeout: float = 15) -> http.client.HTTPConnection:
        return http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)

    def request(self, method: str, path: str, timeout: float = 15) -> tuple[int, bytes]:
        connection = self.connect(timeout)
        try:
            connection.request(method, path, headers=self.headers)
            response = connection.getresponse()
            return response.status, response.read()
        finally:
            connection.close()


@dataclass(frozen=True)
class Engine:
    """Uruchomiony proces pomocniczy."""

    process: subprocess.Popen
    log: Path
    stop_signal: StopSignal


class Backend(threading.Thread):
    """Utrzymuje działający serwer strumienia, dopóki telefon jest podłączony."""

    def __init__(self, log_dir: Path) -> None:
        super().__init__(name="backend", daemon=True)
        self.status = tr("Szukam iPhone'a...")
        self.action: str | None = None  # adres, który naprawia problem opisany w `status`
        self.endpoint: Endpoint | None = None
        self._log_dir = log_dir
        self._halt = threading.Event()
        self._job = Job()
        self._failed = False  # ostatnia próba zawiodła: jej komunikat zostaje na ekranie
        self._revealed: set[str] = set()
        self._next_check = 0.0
        self._misses = 0
        self._no_picture_since: float | None = None

    def stop(self) -> None:
        self._halt.set()
        self.join(GRACE + SERVICE_LIMIT + 2)
        self._job.close()

    def report_picture(self, flowing: bool) -> None:
        """Odbiornik obrazu zgłasza, czy telefon nadaje. Nieruchomy ekran to nadal działające nadawanie."""
        if flowing:
            self._no_picture_since = None
        elif self._no_picture_since is None:
            self._no_picture_since = time.monotonic()

    def run(self) -> None:
        while not self._halt.is_set():
            try:
                udid = next(iter(self._usb_devices()), None)
                if udid is None:
                    diagnosis = diagnose()
                    if diagnosis.status != self.status:
                        log.info("brak iPhone'a: %s", diagnosis.status)
                    self.status, self.action = diagnosis.status, diagnosis.action
                    self._failed = False
                    self._halt.wait(1)
                    continue
                self.action = None
                if not self._developer_mode(udid):
                    self._fail(DEVELOPER_MODE_OFF)
                    self._halt.wait(2)
                    continue
                # Montowanie jest powtarzane przy każdym połączeniu: restart telefonu usuwa obraz,
                # a gdy obraz już jest, polecenie od razu kończy się sukcesem.
                self._progress(tr("Przygotowuję iPhone'a..."))
                if self._mount(udid):
                    self._serve(udid)
            except TimeoutError:
                self._fail(tr("Usługa Apple nie odpowiada. Odłącz i podłącz iPhone'a albo uruchom ponownie komputer"))
            except Exception:
                log.exception("błąd połączenia")
                self._fail(tr("Błąd połączenia, ponawiam..."))
            finally:
                self._job.terminate()
            self._halt.wait(RETRY_DELAY)

    def _progress(self, status: str) -> None:
        """Postęp nie zasłania wskazówki z nieudanej próby, bo użytkownik musi zdążyć ją przeczytać."""
        if not self._failed:
            self.status = status

    def _fail(self, status: str) -> None:
        self._failed = True
        if status != self.status:
            log.warning("%s", status)
        self.status = status

    def _developer_mode(self, udid: str) -> bool:
        """Sprawdza tryb dewelopera, a gdy jest wyłączony, odsłania jego przełącznik w Ustawieniach.

        iOS ukrywa tę opcję, dopóki telefon nie miał kontaktu z narzędziami programistycznymi.
        Sam tryb włącza użytkownik.
        """

        async def check() -> bool:
            lockdown = await create_using_usbmux(serial=udid, autopair=False)
            try:
                if await lockdown.get_developer_mode_status():
                    return True
                if udid not in self._revealed:
                    await AmfiService(lockdown).reveal_developer_mode_option_in_ui()
                    self._revealed.add(udid)
                    log.info("odsłonięto przełącznik trybu dewelopera")
                return False
            finally:
                await lockdown.close()

        try:
            return asyncio.run(asyncio.wait_for(check(), 10))
        except Exception as exc:
            # Np. telefon bez zaufania do komputera: parowaniem zajmuje się montowanie.
            log.info("nie sprawdzono trybu dewelopera: %s", type(exc).__name__)
            return True

    @staticmethod
    def _usb_devices() -> list[str]:
        """Telefony na kablu. TimeoutError, gdy usługa Apple przyjmuje połączenie, ale milczy."""

        async def ask():
            return await asyncio.wait_for(list_devices(), SERVICE_LIMIT)

        try:
            devices = asyncio.run(ask())
        except TimeoutError:
            raise
        except Exception as exc:
            log.debug("usługa Apple USB niedostępna: %s", exc)
            return []
        return [d.serial for d in devices if d.connection_type == "USB"]

    def _spawn(self, name: str, *args: str, password: str = "") -> Engine:
        path = self._log_dir / f"{name}.log"
        stop_signal = StopSignal()
        env = os.environ | ENGINE_ENVIRONMENT | stop_signal.environment
        if password:
            env[engine.PASSWORD_VARIABLE] = password
        with path.open("wb") as output:
            process = subprocess.Popen(
                engine.command(*args),
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                env=env,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        try:
            self._job.add(process)
        except OSError:
            process.kill()
            raise
        return Engine(process, path, stop_signal)

    def _mount(self, udid: str) -> bool:
        mounter = self._spawn("mount", "mounter", "auto-mount", "--udid", udid)
        process = mounter.process
        waited = 0.0
        while process.poll() is None:
            if self._halt.wait(0.2):
                return False
            waited += 0.2
            if waited > 240:
                self._fail(tr("Przygotowanie trwa zbyt długo, ponawiam..."))
                return False
        if process.returncode:
            self._report(mounter, tr("Nie udało się przygotować iPhone'a, ponawiam..."))
        return process.returncode == 0

    def _serve(self, udid: str) -> None:
        self._progress(tr("Łączę z ekranem..."))
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self._misses = 0
        endpoint = Endpoint(port, secrets.token_urlsafe(24))
        server = self._spawn(
            "stream", "developer", "core-device", "display", "serve-web",
            "--udid", udid, "--http-port", str(port), password=endpoint.password,
        )
        started = time.monotonic()
        try:
            while server.process.poll() is None:
                if self._halt.is_set():
                    self._finish(server)
                    return
                if self.endpoint is None and self._ready(endpoint):
                    log.info("serwer strumienia gotowy")
                    self._no_picture_since = time.monotonic()
                    self.endpoint = endpoint
                    self._failed = False
                if not self._still_connected(udid):
                    # Sam serwer zauważa brak kabla dopiero po kilkudziesięciu sekundach.
                    log.info("iPhone odłączony")
                    return
                if problem := self._stuck(started):
                    log.warning("uruchamiam serwer od nowa: %s", problem)
                    self._fail(tr("iPhone nie wysyła obrazu. Odblokuj go, łączę ponownie..."))
                    self.endpoint = None
                    self._finish(server)
                    return
                self._halt.wait(0.3)
        finally:
            self.endpoint = None
        self._report(server, tr("Utracono połączenie, ponawiam..."))

    def _stuck(self, started: float) -> str | None:
        """Serwer może działać, choć telefon dawno przestał nadawać, i sam się z tego nie podniesie."""
        now = time.monotonic()
        if self.endpoint is None:
            return "serwer nie wystartował" if now - started > READY_LIMIT else None
        since = self._no_picture_since
        return "brak obrazu" if since is not None and now - since > PICTURE_LIMIT else None

    def _still_connected(self, udid: str) -> bool:
        """Co sekundę sprawdza kabel. Pojedynczy brak odpowiedzi usługi Apple jeszcze nic nie znaczy."""
        now = time.monotonic()
        if now >= self._next_check:
            self._next_check = now + 1
            try:
                self._misses = 0 if udid in self._usb_devices() else self._misses + 1
            except TimeoutError:
                log.debug("usługa Apple milczy")  # o zerwaniu obrazu zdecyduje `_stuck`
        return self._misses < 3

    @staticmethod
    def _finish(server: Engine) -> None:
        """Pozwala serwerowi zakończyć sesję na telefonie, inaczej zostałaby tam ikona udostępniania."""
        server.stop_signal.send()
        try:
            server.process.wait(GRACE)
            log.info("sesja na iPhonie zakończona")
        except subprocess.TimeoutExpired:
            log.warning("serwer strumienia nie zakończył się w %d s", GRACE)

    @staticmethod
    def _ready(endpoint: Endpoint) -> bool:
        try:
            return endpoint.request("GET", "/", timeout=2)[0] == 200
        except (OSError, http.client.HTTPException):
            return False

    def _report(self, failed: Engine, default: str) -> None:
        message, hint = explain(failed.log.read_text("utf-8", "replace"), default)
        log.error("%s: %s", failed.log.stem, message)
        self._fail(hint)
