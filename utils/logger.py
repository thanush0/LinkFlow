"""
LinkView007 – Logging Setup
"""

import logging
import logging.handlers
import os
from config import config


def setup_logging() -> None:
    """Configure root logger with file + console handlers.

    Safe to call multiple times — handlers are only attached once so that
    uvicorn's module re-imports (which trigger bot.py → setup_logging again)
    do not produce duplicate log lines.
    """
    root = logging.getLogger()

    # Skip if already configured to avoid duplicate handlers on re-import.
    if root.handlers:
        return

    os.makedirs(os.path.dirname(config.LOG_FILE), exist_ok=True)

    fmt = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    datefmt = "%Y-%m-%d %H:%M:%S"
    formatter = logging.Formatter(fmt, datefmt=datefmt)

    root.setLevel(getattr(logging, config.LOG_LEVEL.upper(), logging.INFO))

    # Console
    ch = logging.StreamHandler()
    ch.setFormatter(formatter)
    root.addHandler(ch)

    # Rotating file
    fh = logging.handlers.RotatingFileHandler(
        config.LOG_FILE, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    fh.setFormatter(formatter)
    root.addHandler(fh)

    # Silence noisy third-party loggers
    for lib in ("httpx", "httpcore", "telegram", "aiohttp"):
        logging.getLogger(lib).setLevel(logging.WARNING)