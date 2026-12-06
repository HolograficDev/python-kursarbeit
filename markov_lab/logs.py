from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

from .storage.database import Storage

LOGGER_NAME = "markov_lab"
FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


class DatabaseHandler(logging.Handler):
    def __init__(self, storage: Storage, level: int = logging.INFO) -> None:
        super().__init__(level)
        self.storage = storage

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.storage.add_event(record.levelname, record.name, record.getMessage())
        except Exception:
            self.handleError(record)


def setup_logging(
    log_file: Optional[Path] = None,
    storage: Optional[Storage] = None,
    level: int = logging.DEBUG,
    console: bool = True,
) -> logging.Logger:
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    logger.propagate = False
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    formatter = logging.Formatter(FORMAT)
    if log_file is not None:
        file_handler = RotatingFileHandler(
            log_file, maxBytes=512_000, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    if console:
        stream = logging.StreamHandler()
        stream.setLevel(logging.INFO)
        stream.setFormatter(formatter)
        logger.addHandler(stream)
    if storage is not None:
        logger.addHandler(DatabaseHandler(storage))
    return logger
