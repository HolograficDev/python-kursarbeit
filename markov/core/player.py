from __future__ import annotations

from typing import Optional

from .markov import RunResult, Step


class Player:
    def __init__(self, result: RunResult) -> None:
        self.result = result
        self.index = 0

    @property
    def total(self) -> int:
        return len(self.result.steps)

    @property
    def at_start(self) -> bool:
        return self.index == 0

    @property
    def at_end(self) -> bool:
        return self.index >= self.total

    @property
    def current_word(self) -> str:
        if self.index == 0:
            return self.result.source
        return self.result.steps[self.index - 1].after

    @property
    def current_step(self) -> Optional[Step]:
        if self.index == 0:
            return None
        return self.result.steps[self.index - 1]

    @property
    def progress(self) -> float:
        return 1.0 if self.total == 0 else self.index / self.total

    def forward(self) -> Optional[Step]:
        if self.at_end:
            return None
        self.index += 1
        return self.current_step

    def backward(self) -> Optional[Step]:
        if self.at_start:
            return None
        self.index -= 1
        return self.current_step

    def reset(self) -> None:
        self.index = 0

    def to_end(self) -> None:
        self.index = self.total

    def seek(self, index: int) -> None:
        self.index = max(0, min(index, self.total))
