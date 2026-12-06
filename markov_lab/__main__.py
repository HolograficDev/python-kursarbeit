from __future__ import annotations

import logging
import sys

from . import APP_NAME
from .config import database_path, log_path
from .core.presets import PRESETS
from .logs import setup_logging
from .services import AppService
from .storage.database import Storage


def build_service() -> AppService:
    storage = Storage(database_path())
    setup_logging(log_path(), storage)
    service = AppService(storage)
    if not service.restore_session():
        service.apply_preset(PRESETS[0])
    return service


def main() -> int:
    from PyQt6.QtWidgets import QApplication

    from .gui.main_window import MainWindow

    service = build_service()
    logging.getLogger("markov_lab").info("Запуск приложения %s", APP_NAME)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    window = MainWindow(service)
    window.show()
    code = app.exec()
    service.storage.close()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
