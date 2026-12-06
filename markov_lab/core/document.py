from __future__ import annotations

from collections import deque
from typing import Callable, Optional

from .markov import Rule, format_rule
from .undo import Command, UndoStack

Listener = Callable[[], None]


class Document:
    def __init__(self, name: str = "Без названия") -> None:
        self.name = name
        self.input_text = ""
        self.alphabet = ""
        self.rules: list[Rule] = []
        self.undo_stack = UndoStack()
        self.trash: deque[tuple[int, Rule]] = deque(maxlen=50)
        self._listeners: list[Listener] = []
        self.modified = False

    def subscribe(self, listener: Listener) -> None:
        self._listeners.append(listener)

    def notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    def _execute(self, command: Command) -> None:
        self.undo_stack.push(command)
        self.modified = True
        self.notify()

    def load(self, name: str, input_text: str, rules: list[Rule], alphabet: str = "") -> None:
        self.name = name
        self.input_text = input_text
        self.alphabet = alphabet
        self.rules = list(rules)
        self.undo_stack.clear()
        self.trash.clear()
        self.modified = False
        self.notify()

    def add_rule(self, rule: Rule, index: Optional[int] = None) -> None:
        position = len(self.rules) if index is None else index
        self._execute(_AddRule(self, position, rule))

    def remove_rule(self, index: int) -> Rule:
        rule = self.rules[index]
        self._execute(_RemoveRule(self, index, rule))
        return rule

    def edit_rule(self, index: int, new_rule: Rule) -> None:
        if self.rules[index] == new_rule:
            return
        self._execute(_EditRule(self, index, self.rules[index], new_rule))

    def move_rule(self, index: int, offset: int) -> bool:
        target = index + offset
        if not (0 <= index < len(self.rules) and 0 <= target < len(self.rules)):
            return False
        self._execute(_MoveRule(self, index, target))
        return True

    def set_input(self, text: str) -> None:
        if text == self.input_text:
            return
        self._execute(_SetInput(self, self.input_text, text))

    def clear_rules(self) -> None:
        if not self.rules:
            return
        self._execute(_ClearRules(self, list(self.rules)))

    def replace_rules(self, rules: list[Rule], title: str = "Замена правил") -> None:
        self._execute(_ReplaceRules(self, list(self.rules), list(rules), title))

    def restore_last_deleted(self) -> Optional[Rule]:
        if not self.trash:
            return None
        index, rule = self.trash.pop()
        index = min(index, len(self.rules))
        self._execute(_AddRule(self, index, rule, "Восстановление правила"))
        return rule

    def undo(self) -> Optional[Command]:
        command = self.undo_stack.undo()
        if command is not None:
            self.modified = True
            self.notify()
        return command

    def redo(self) -> Optional[Command]:
        command = self.undo_stack.redo()
        if command is not None:
            self.modified = True
            self.notify()
        return command

    @property
    def rule_lines(self) -> list[str]:
        return [format_rule(rule) for rule in self.rules]


class _AddRule(Command):
    def __init__(self, doc: Document, index: int, rule: Rule, description: str = "Добавление правила") -> None:
        self.doc, self.index, self.rule = doc, index, rule
        self.description = description

    def redo(self) -> None:
        self.doc.rules.insert(self.index, self.rule)

    def undo(self) -> None:
        del self.doc.rules[self.index]


class _RemoveRule(Command):
    description = "Удаление правила"

    def __init__(self, doc: Document, index: int, rule: Rule) -> None:
        self.doc, self.index, self.rule = doc, index, rule

    def redo(self) -> None:
        del self.doc.rules[self.index]
        self.doc.trash.append((self.index, self.rule))

    def undo(self) -> None:
        self.doc.rules.insert(self.index, self.rule)
        if self.doc.trash and self.doc.trash[-1] == (self.index, self.rule):
            self.doc.trash.pop()


class _EditRule(Command):
    description = "Изменение правила"

    def __init__(self, doc: Document, index: int, old: Rule, new: Rule) -> None:
        self.doc, self.index, self.old, self.new = doc, index, old, new

    def redo(self) -> None:
        self.doc.rules[self.index] = self.new

    def undo(self) -> None:
        self.doc.rules[self.index] = self.old


class _MoveRule(Command):
    description = "Перемещение правила"

    def __init__(self, doc: Document, source: int, target: int) -> None:
        self.doc, self.source, self.target = doc, source, target

    def _swap(self, a: int, b: int) -> None:
        rules = self.doc.rules
        rules[a], rules[b] = rules[b], rules[a]

    def redo(self) -> None:
        self._swap(self.source, self.target)

    def undo(self) -> None:
        self._swap(self.target, self.source)


class _SetInput(Command):
    description = "Изменение входного слова"

    def __init__(self, doc: Document, old: str, new: str) -> None:
        self.doc, self.old, self.new = doc, old, new

    def redo(self) -> None:
        self.doc.input_text = self.new

    def undo(self) -> None:
        self.doc.input_text = self.old


class _ClearRules(Command):
    description = "Очистка списка правил"

    def __init__(self, doc: Document, snapshot: list[Rule]) -> None:
        self.doc, self.snapshot = doc, snapshot

    def redo(self) -> None:
        self.doc.rules.clear()

    def undo(self) -> None:
        self.doc.rules[:] = self.snapshot


class _ReplaceRules(Command):
    def __init__(self, doc: Document, old: list[Rule], new: list[Rule], title: str) -> None:
        self.doc, self.old, self.new = doc, old, new
        self.description = title

    def redo(self) -> None:
        self.doc.rules[:] = self.new

    def undo(self) -> None:
        self.doc.rules[:] = self.old
