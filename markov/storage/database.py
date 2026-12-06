from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS algorithms (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    alphabet    TEXT NOT NULL DEFAULT '',
    input_text  TEXT NOT NULL DEFAULT '',
    rules_text  TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    deleted_at  TEXT
);
CREATE TABLE IF NOT EXISTS labels (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS algorithm_labels (
    algorithm_id INTEGER NOT NULL REFERENCES algorithms(id) ON DELETE CASCADE,
    label_id     INTEGER NOT NULL REFERENCES labels(id) ON DELETE CASCADE,
    PRIMARY KEY (algorithm_id, label_id)
);
CREATE TABLE IF NOT EXISTS runs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    algorithm_id INTEGER REFERENCES algorithms(id) ON DELETE SET NULL,
    title        TEXT NOT NULL,
    input_text   TEXT NOT NULL,
    output_text  TEXT NOT NULL,
    steps        INTEGER NOT NULL,
    status       TEXT NOT NULL,
    duration_ms  REAL NOT NULL,
    created_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    level      TEXT NOT NULL,
    logger     TEXT NOT NULL,
    message    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class AlgorithmRecord:
    id: int
    name: str
    description: str
    alphabet: str
    input_text: str
    rules_text: str
    created_at: str
    updated_at: str
    labels: list[str] = field(default_factory=list)


@dataclass
class RunRecord:
    id: int
    algorithm_id: Optional[int]
    title: str
    input_text: str
    output_text: str
    steps: int
    status: str
    duration_ms: float
    created_at: str


@dataclass
class EventRecord:
    id: int
    created_at: str
    level: str
    logger: str
    message: str


class Storage:
    def __init__(self, path: str | Path = ":memory:") -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = str(path)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._transaction() as cur:
            cur.execute("PRAGMA foreign_keys = ON")
        with self._transaction() as cur:
            cur.executescript(SCHEMA)

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Cursor]:
        with self._lock:
            cursor = self._conn.cursor()
            try:
                yield cursor
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise
            finally:
                cursor.close()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def save_algorithm(
        self,
        name: str,
        rules_text: str,
        input_text: str = "",
        description: str = "",
        alphabet: str = "",
    ) -> int:
        now = _now()
        with self._transaction() as cur:
            row = cur.execute("SELECT id FROM algorithms WHERE name = ?", (name,)).fetchone()
            if row:
                cur.execute(
                    "UPDATE algorithms SET description=?, alphabet=?, input_text=?, rules_text=?, "
                    "updated_at=?, deleted_at=NULL WHERE id=?",
                    (description, alphabet, input_text, rules_text, now, row["id"]),
                )
                return int(row["id"])
            cur.execute(
                "INSERT INTO algorithms (name, description, alphabet, input_text, rules_text, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (name, description, alphabet, input_text, rules_text, now, now),
            )
            return int(cur.lastrowid)

    def _labels_of(self, cur: sqlite3.Cursor, algorithm_id: int) -> list[str]:
        rows = cur.execute(
            "SELECT l.name FROM labels l JOIN algorithm_labels al ON al.label_id = l.id "
            "WHERE al.algorithm_id = ? ORDER BY l.name",
            (algorithm_id,),
        ).fetchall()
        return [r["name"] for r in rows]

    def _to_record(self, cur: sqlite3.Cursor, row: sqlite3.Row) -> AlgorithmRecord:
        return AlgorithmRecord(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            alphabet=row["alphabet"],
            input_text=row["input_text"],
            rules_text=row["rules_text"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            labels=self._labels_of(cur, row["id"]),
        )

    def get_algorithm(self, algorithm_id: int) -> Optional[AlgorithmRecord]:
        with self._transaction() as cur:
            row = cur.execute(
                "SELECT * FROM algorithms WHERE id=? AND deleted_at IS NULL", (algorithm_id,)
            ).fetchone()
            return self._to_record(cur, row) if row else None

    def find_algorithm(self, name: str) -> Optional[AlgorithmRecord]:
        with self._transaction() as cur:
            row = cur.execute(
                "SELECT * FROM algorithms WHERE name=? AND deleted_at IS NULL", (name,)
            ).fetchone()
            return self._to_record(cur, row) if row else None

    def list_algorithms(self, label: Optional[str] = None) -> list[AlgorithmRecord]:
        with self._transaction() as cur:
            if label:
                rows = cur.execute(
                    "SELECT a.* FROM algorithms a "
                    "JOIN algorithm_labels al ON al.algorithm_id = a.id "
                    "JOIN labels l ON l.id = al.label_id "
                    "WHERE a.deleted_at IS NULL AND l.name = ? ORDER BY a.name",
                    (label,),
                ).fetchall()
            else:
                rows = cur.execute(
                    "SELECT * FROM algorithms WHERE deleted_at IS NULL ORDER BY name"
                ).fetchall()
            return [self._to_record(cur, row) for row in rows]

    def delete_algorithm(self, algorithm_id: int) -> bool:
        with self._transaction() as cur:
            cur.execute(
                "UPDATE algorithms SET deleted_at=? WHERE id=? AND deleted_at IS NULL",
                (_now(), algorithm_id),
            )
            return cur.rowcount > 0

    def restore_last_deleted(self) -> Optional[AlgorithmRecord]:
        with self._transaction() as cur:
            row = cur.execute(
                "SELECT * FROM algorithms WHERE deleted_at IS NOT NULL "
                "ORDER BY deleted_at DESC, id DESC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            cur.execute("UPDATE algorithms SET deleted_at=NULL WHERE id=?", (row["id"],))
            fresh = cur.execute("SELECT * FROM algorithms WHERE id=?", (row["id"],)).fetchone()
            return self._to_record(cur, fresh)

    def count_deleted(self) -> int:
        with self._transaction() as cur:
            return int(cur.execute(
                "SELECT COUNT(*) FROM algorithms WHERE deleted_at IS NOT NULL"
            ).fetchone()[0])

    def add_label(self, algorithm_id: int, label: str) -> None:
        label = label.strip()
        if not label:
            raise ValueError("Пустая метка")
        with self._transaction() as cur:
            cur.execute("INSERT OR IGNORE INTO labels (name) VALUES (?)", (label,))
            label_id = cur.execute("SELECT id FROM labels WHERE name=?", (label,)).fetchone()["id"]
            cur.execute(
                "INSERT OR IGNORE INTO algorithm_labels (algorithm_id, label_id) VALUES (?, ?)",
                (algorithm_id, label_id),
            )

    def remove_label(self, algorithm_id: int, label: str) -> None:
        with self._transaction() as cur:
            cur.execute(
                "DELETE FROM algorithm_labels WHERE algorithm_id=? AND label_id="
                "(SELECT id FROM labels WHERE name=?)",
                (algorithm_id, label),
            )

    def list_labels(self) -> list[str]:
        with self._transaction() as cur:
            rows = cur.execute(
                "SELECT DISTINCT l.name FROM labels l "
                "JOIN algorithm_labels al ON al.label_id = l.id "
                "JOIN algorithms a ON a.id = al.algorithm_id "
                "WHERE a.deleted_at IS NULL ORDER BY l.name"
            ).fetchall()
            return [r["name"] for r in rows]

    def add_run(
        self,
        title: str,
        input_text: str,
        output_text: str,
        steps: int,
        status: str,
        duration_ms: float,
        algorithm_id: Optional[int] = None,
    ) -> int:
        with self._transaction() as cur:
            cur.execute(
                "INSERT INTO runs (algorithm_id, title, input_text, output_text, steps, status, "
                "duration_ms, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (algorithm_id, title, input_text, output_text, steps, status, duration_ms, _now()),
            )
            return int(cur.lastrowid)

    def list_runs(self, limit: int = 100) -> list[RunRecord]:
        with self._transaction() as cur:
            rows = cur.execute(
                "SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [RunRecord(**dict(row)) for row in rows]

    def clear_runs(self) -> int:
        with self._transaction() as cur:
            cur.execute("DELETE FROM runs")
            return cur.rowcount

    def add_event(self, level: str, logger: str, message: str) -> None:
        with self._transaction() as cur:
            cur.execute(
                "INSERT INTO events (created_at, level, logger, message) VALUES (?, ?, ?, ?)",
                (_now(), level, logger, message),
            )

    def list_events(self, limit: int = 200) -> list[EventRecord]:
        with self._transaction() as cur:
            rows = cur.execute(
                "SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [EventRecord(**dict(row)) for row in rows]

    def get_setting(self, key: str, default: str = "") -> str:
        with self._transaction() as cur:
            row = cur.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self._transaction() as cur:
            cur.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )
