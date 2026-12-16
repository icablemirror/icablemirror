import logging
import os
import sys
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

from icablemirror.stopsignal import interrupt_on_signal

ENGINE_FLAG = "--engine"


def run_engine() -> int:
    """Tryb procesu potomnego: polecenia pymobiledevice3."""
    # Program okienkowy nie dostaje od Pythona standardowych strumieni, choć uchwyt pliku logu istnieje.
    if sys.stdout is None:
        import ctypes
        import msvcrt

        get_handle = ctypes.windll.kernel32.GetStdHandle
        get_handle.restype = ctypes.c_void_p
        descriptor = msvcrt.open_osfhandle(get_handle(-11), os.O_APPEND)
        sys.stdout = sys.stderr = open(descriptor, "w", encoding="utf-8", errors="replace", buffering=1)
    if sys.stdin is None:
        sys.stdin = open(os.devnull)
    interrupt_on_signal()
    sys.argv = ["pymobiledevice3", *sys.argv[2:]]
    try:
        from pymobiledevice3.__main__ import main as engine

        return engine() or 0
    except Exception:
        # Bez tego program okienkowy pokazuje okno błędu zamiast zapisać go w logu.
        traceback.print_exc()
        return 1


def main() -> None:
    log_dir = Path(os.environ["LOCALAPPDATA"]) / "iCableMirror"
    log_dir.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(log_dir / "app.log", maxBytes=500_000, backupCount=1, encoding="utf-8")
    logging.basicConfig(
        level=logging.WARNING, handlers=[handler], format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    logger = logging.getLogger("icablemirror")
    logger.setLevel(logging.INFO)
    try:
        from icablemirror import instance

        if not instance.acquire():
            return
        from icablemirror.app import App

        App(log_dir).run()
    except Exception:
        logger.exception("aplikacja zakończona błędem")
        raise


if __name__ == "__main__":
    if sys.argv[1:2] == [ENGINE_FLAG]:
        sys.exit(run_engine())
    main()
