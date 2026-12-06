from __future__ import annotations

from abc import ABC, abstractmethod
from collections import deque
from typing import Optional


class Command(ABC):
    description: str = "Действие"

    @abstractmethod
    def redo(self) -> None:
        ...

    @abstractmethod
    def undo(self) -> None:
        ...


class UndoStack:
    def __init__(self, limit: int = 100) -> None:
        self._undo: deque[Command] = deque(maxlen=limit)
        self._redo: list[Command] = []

    def push(self, command: Command) -> None:
        command.redo()
        self._undo.append(command)
        self._redo.clear()

    def undo(self) -> Optional[Command]:
        if not self._undo:
            return None
        command = self._undo.pop()
        command.undo()
        self._redo.append(command)
        return command

    def redo(self) -> Optional[Command]:
        if not self._redo:
            return None
        command = self._redo.pop()
        command.redo()
        self._undo.append(command)
        return command

    def clear(self) -> None:
        self._undo.clear()
        self._redo.clear()

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    @property
    def undo_text(self) -> str:
        return self._undo[-1].description if self._undo else ""

    @property
    def redo_text(self) -> str:
        return self._redo[-1].description if self._redo else ""

    def __len__(self) -> int:
        return len(self._undo)
