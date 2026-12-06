from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Generator, Iterable, Optional, Sequence

ARROW = "->"
EMPTY_SYMBOL = "ε"
COMMENT_PREFIX = "//"
DEFAULT_MAX_STEPS = 10_000


class MarkovError(Exception):
    pass


class RuleSyntaxError(MarkovError):
    def __init__(self, message: str, line_no: Optional[int] = None) -> None:
        self.line_no = line_no
        prefix = f"Строка {line_no}: " if line_no else ""
        super().__init__(prefix + message)


class AlphabetError(MarkovError):
    pass


class Status(str, Enum):
    FINISHED = "finished"
    TERMINATED = "terminated"
    LIMIT = "limit"


STATUS_TITLES = {
    Status.FINISHED: "Остановка: нет применимых подстановок",
    Status.TERMINATED: "Остановка: применена заключительная подстановка",
    Status.LIMIT: "Остановка: превышен лимит шагов",
}


@dataclass(frozen=True)
class Rule:
    pattern: str
    replacement: str
    terminal: bool = False

    def matches(self, word: str) -> int:
        return word.find(self.pattern)

    def __str__(self) -> str:
        return format_rule(self)


@dataclass(frozen=True)
class Step:
    number: int
    rule_index: int
    position: int
    before: str
    after: str
    pattern: str
    replacement: str
    terminal: bool


@dataclass
class RunResult:
    source: str
    output: str
    status: Status
    steps: list[Step] = field(default_factory=list)

    @property
    def steps_count(self) -> int:
        return len(self.steps)

    @property
    def status_title(self) -> str:
        return STATUS_TITLES[self.status]


def _decode_side(raw: str) -> str:
    text = raw.strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        return text[1:-1]
    if text == EMPTY_SYMBOL:
        return ""
    return text


def _encode_side(value: str) -> str:
    if value == "":
        return EMPTY_SYMBOL
    if value != value.strip() or value in ('"', EMPTY_SYMBOL):
        return f'"{value}"'
    return value


def side_to_text(value: str) -> str:
    return _encode_side(value)


def text_to_side(text: str) -> str:
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        return text[1:-1]
    if text == EMPTY_SYMBOL:
        return ""
    return text


def parse_rule(line: str, line_no: Optional[int] = None) -> Rule:
    index = line.find(ARROW)
    if index < 0:
        raise RuleSyntaxError("отсутствует стрелка «->»", line_no)
    pattern = _decode_side(line[:index])
    rest = line[index + len(ARROW):]
    terminal = rest.startswith(".")
    if terminal:
        rest = rest[1:]
    replacement = _decode_side(rest)
    return Rule(pattern, replacement, terminal)


def parse_rules(text: str) -> list[Rule]:
    rules: list[Rule] = []
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith(COMMENT_PREFIX):
            continue
        rules.append(parse_rule(line, number))
    return rules


def format_rule(rule: Rule) -> str:
    arrow = ARROW + ("." if rule.terminal else "")
    return f"{_encode_side(rule.pattern)} {arrow} {_encode_side(rule.replacement)}"


def format_rules(rules: Iterable[Rule]) -> str:
    return "\n".join(format_rule(rule) for rule in rules)


def check_alphabet(word: str, alphabet: str) -> None:
    if not alphabet:
        return
    allowed = set(alphabet)
    bad = sorted({ch for ch in word if ch not in allowed})
    if bad:
        raise AlphabetError("Символы вне алфавита: " + " ".join(repr(ch) for ch in bad))


def find_applicable(rules: Sequence[Rule], word: str) -> Optional[tuple[int, int]]:
    for index, rule in enumerate(rules):
        position = rule.matches(word)
        if position >= 0:
            return index, position
    return None


def iter_steps(
    rules: Sequence[Rule],
    word: str,
    max_steps: int = DEFAULT_MAX_STEPS,
) -> Generator[Step, None, Status]:
    current = word
    number = 0
    while True:
        found = find_applicable(rules, current)
        if found is None:
            return Status.FINISHED
        if number >= max_steps:
            return Status.LIMIT
        index, position = found
        rule = rules[index]
        end = position + len(rule.pattern)
        updated = current[:position] + rule.replacement + current[end:]
        number += 1
        yield Step(
            number=number,
            rule_index=index,
            position=position,
            before=current,
            after=updated,
            pattern=rule.pattern,
            replacement=rule.replacement,
            terminal=rule.terminal,
        )
        current = updated
        if rule.terminal:
            return Status.TERMINATED


def run(
    rules: Sequence[Rule],
    word: str,
    max_steps: int = DEFAULT_MAX_STEPS,
    alphabet: str = "",
) -> RunResult:
    check_alphabet(word, alphabet)
    generator = iter_steps(rules, word, max_steps)
    steps: list[Step] = []
    while True:
        try:
            steps.append(next(generator))
        except StopIteration as stop:
            status = stop.value
            break
    output = steps[-1].after if steps else word
    return RunResult(source=word, output=output, status=status, steps=steps)


def apply_once(rules: Sequence[Rule], word: str) -> Optional[Step]:
    generator = iter_steps(rules, word, max_steps=1)
    try:
        return next(generator)
    except StopIteration:
        return None
