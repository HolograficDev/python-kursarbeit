from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Optional

from .core import markov
from .core.document import Document
from .core.markov import RunResult, format_rules, parse_rules
from .core.presets import Preset
from .core.serialization import load_project, save_project
from .storage.database import AlgorithmRecord, Storage

log = logging.getLogger("markov_lab.service")

SESSION_KEY = "last_session"


class AppService:
    def __init__(self, storage: Storage, document: Optional[Document] = None) -> None:
        self.storage = storage
        self.document = document or Document()
        self.current_algorithm_id: Optional[int] = None

    def new_document(self) -> None:
        self.document.load("Без названия", "", [])
        self.current_algorithm_id = None
        log.info("Создан новый документ")

    def apply_preset(self, preset: Preset) -> None:
        self.document.load(preset.title, preset.sample_input, preset.rules, preset.alphabet)
        self.current_algorithm_id = None
        log.info("Загружен пример «%s»", preset.title)

    def run(self, max_steps: int = markov.DEFAULT_MAX_STEPS) -> RunResult:
        doc = self.document
        started = time.perf_counter()
        try:
            result = markov.run(doc.rules, doc.input_text, max_steps, doc.alphabet)
        except markov.MarkovError as exc:
            log.warning("Запуск отклонён: %s", exc)
            raise
        elapsed = (time.perf_counter() - started) * 1000
        self.storage.add_run(
            title=doc.name,
            input_text=doc.input_text,
            output_text=result.output,
            steps=result.steps_count,
            status=result.status.value,
            duration_ms=elapsed,
            algorithm_id=self.current_algorithm_id,
        )
        log.info(
            "Запуск «%s»: %d шагов, статус %s, %.2f мс",
            doc.name, result.steps_count, result.status.value, elapsed,
        )
        return result

    def save_to_db(self, name: str, description: str = "") -> int:
        doc = self.document
        name = name.strip() or doc.name
        algorithm_id = self.storage.save_algorithm(
            name=name,
            rules_text=format_rules(doc.rules),
            input_text=doc.input_text,
            description=description,
            alphabet=doc.alphabet,
        )
        doc.name = name
        doc.modified = False
        self.current_algorithm_id = algorithm_id
        log.info("Алгоритм «%s» сохранён в базе данных (id=%d)", name, algorithm_id)
        return algorithm_id

    def open_from_db(self, algorithm_id: int) -> AlgorithmRecord:
        record = self.storage.get_algorithm(algorithm_id)
        if record is None:
            raise KeyError(f"Алгоритм id={algorithm_id} не найден")
        self.document.load(
            record.name, record.input_text, parse_rules(record.rules_text), record.alphabet
        )
        self.current_algorithm_id = record.id
        log.info("Алгоритм «%s» загружен из базы данных", record.name)
        return record

    def delete_from_db(self, algorithm_id: int) -> bool:
        deleted = self.storage.delete_algorithm(algorithm_id)
        if deleted:
            if self.current_algorithm_id == algorithm_id:
                self.current_algorithm_id = None
            log.info("Алгоритм id=%d перемещён в корзину", algorithm_id)
        return deleted

    def restore_deleted_from_db(self) -> Optional[AlgorithmRecord]:
        record = self.storage.restore_last_deleted()
        if record:
            log.info("Восстановлен алгоритм «%s»", record.name)
        return record

    def add_label(self, label: str) -> None:
        if self.current_algorithm_id is None:
            raise ValueError("Сначала сохраните алгоритм в базе данных")
        self.storage.add_label(self.current_algorithm_id, label)
        log.info("Метка «%s» добавлена", label.strip())

    def remove_label(self, label: str) -> None:
        if self.current_algorithm_id is not None:
            self.storage.remove_label(self.current_algorithm_id, label)
            log.info("Метка «%s» удалена", label)

    def export_json(self, path: Path) -> None:
        doc = self.document
        save_project(path, doc.name, doc.input_text, doc.rules, doc.alphabet)
        log.info("Проект экспортирован в %s", path)

    def import_json(self, path: Path) -> None:
        data = load_project(path)
        self.document.load(data["name"], data["input"], data["rules"], data["alphabet"])
        self.current_algorithm_id = None
        log.info("Проект импортирован из %s", path)

    def save_session(self) -> None:
        doc = self.document
        payload = {
            "name": doc.name,
            "input": doc.input_text,
            "alphabet": doc.alphabet,
            "rules": format_rules(doc.rules),
            "algorithm_id": self.current_algorithm_id,
        }
        self.storage.set_setting(SESSION_KEY, json.dumps(payload, ensure_ascii=False))

    def restore_session(self) -> bool:
        raw = self.storage.get_setting(SESSION_KEY)
        if not raw:
            return False
        try:
            payload = json.loads(raw)
            rules = parse_rules(payload["rules"])
        except (json.JSONDecodeError, KeyError, markov.MarkovError):
            log.warning("Сохранённая сессия повреждена и пропущена")
            return False
        self.document.load(
            payload["name"], payload["input"], rules, payload.get("alphabet", "")
        )
        self.current_algorithm_id = payload.get("algorithm_id")
        log.info("Сессия восстановлена из базы данных")
        return True
