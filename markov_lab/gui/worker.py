from __future__ import annotations

import logging

from PyQt6.QtCore import QObject, QThread, pyqtSignal

from ..core.markov import MarkovError
from ..services import AppService

log = logging.getLogger("markov_lab.worker")


class RunWorker(QThread):
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, service: AppService, max_steps: int, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._service = service
        self._max_steps = max_steps

    def run(self) -> None:
        try:
            result = self._service.run(self._max_steps)
        except MarkovError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:
            log.exception("Непредвиденная ошибка при выполнении алгоритма")
            self.failed.emit(f"Внутренняя ошибка: {exc}")
        else:
            self.succeeded.emit(result)
