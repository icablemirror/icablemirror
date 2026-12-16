import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from icablemirror import engine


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
    if sys.argv[1:2] == [engine.FLAG]:
        sys.exit(engine.run())
    main()
