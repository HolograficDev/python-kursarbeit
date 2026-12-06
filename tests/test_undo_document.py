from markov_lab.core.document import Document
from markov_lab.core.markov import Rule
from markov_lab.core.undo import Command, UndoStack


class Counter(Command):
    description = "inc"

    def __init__(self, box):
        self.box = box

    def redo(self):
        self.box.append(1)

    def undo(self):
        self.box.pop()


def test_stack_push_undo_redo():
    box = []
    stack = UndoStack()
    stack.push(Counter(box))
    assert box == [1] and stack.can_undo and not stack.can_redo
    stack.undo()
    assert box == [] and stack.can_redo
    stack.redo()
    assert box == [1]


def test_push_clears_redo_branch():
    box = []
    stack = UndoStack()
    stack.push(Counter(box))
    stack.undo()
    stack.push(Counter(box))
    assert not stack.can_redo


def test_stack_limit():
    stack = UndoStack(limit=3)
    for _ in range(10):
        stack.push(Counter([]))
    assert len(stack) == 3


def test_undo_on_empty_stack_returns_none():
    assert UndoStack().undo() is None
    assert UndoStack().redo() is None


def make_doc():
    doc = Document()
    doc.add_rule(Rule("a", "b"))
    doc.add_rule(Rule("c", "d"))
    doc.add_rule(Rule("e", "f"))
    return doc


def test_add_and_undo_add():
    doc = make_doc()
    doc.undo()
    assert [r.pattern for r in doc.rules] == ["a", "c"]
    doc.redo()
    assert [r.pattern for r in doc.rules] == ["a", "c", "e"]


def test_remove_rule_and_undo_restores_position():
    doc = make_doc()
    doc.remove_rule(1)
    assert [r.pattern for r in doc.rules] == ["a", "e"]
    doc.undo()
    assert [r.pattern for r in doc.rules] == ["a", "c", "e"]


def test_restore_last_deleted_rule():
    doc = make_doc()
    doc.remove_rule(0)
    doc.remove_rule(0)
    restored = doc.restore_last_deleted()
    assert restored == Rule("c", "d")
    assert [r.pattern for r in doc.rules] == ["c", "e"]


def test_restore_last_deleted_nothing_to_restore():
    assert Document().restore_last_deleted() is None


def test_undo_remove_does_not_leave_duplicate_in_trash():
    doc = make_doc()
    doc.remove_rule(1)
    doc.undo()
    assert doc.restore_last_deleted() is None


def test_edit_rule_undo():
    doc = make_doc()
    doc.edit_rule(0, Rule("x", "y", True))
    assert doc.rules[0] == Rule("x", "y", True)
    doc.undo()
    assert doc.rules[0] == Rule("a", "b")


def test_edit_with_same_value_is_not_recorded():
    doc = make_doc()
    size = len(doc.undo_stack)
    doc.edit_rule(0, Rule("a", "b"))
    assert len(doc.undo_stack) == size


def test_move_rule_up_and_down():
    doc = make_doc()
    assert doc.move_rule(2, -1)
    assert [r.pattern for r in doc.rules] == ["a", "e", "c"]
    doc.undo()
    assert [r.pattern for r in doc.rules] == ["a", "c", "e"]


def test_move_out_of_bounds_is_rejected():
    doc = make_doc()
    assert not doc.move_rule(0, -1)
    assert not doc.move_rule(2, 1)


def test_clear_rules_undo():
    doc = make_doc()
    doc.clear_rules()
    assert doc.rules == []
    doc.undo()
    assert len(doc.rules) == 3


def test_set_input_undo_redo():
    doc = Document()
    doc.set_input("abc")
    assert doc.input_text == "abc"
    doc.undo()
    assert doc.input_text == ""
    doc.redo()
    assert doc.input_text == "abc"


def test_listeners_are_notified_and_modified_flag_set():
    doc = Document()
    calls = []
    doc.subscribe(lambda: calls.append(1))
    doc.add_rule(Rule("a", "b"))
    assert calls and doc.modified


def test_load_resets_history_and_flag():
    doc = make_doc()
    doc.load("x", "in", [Rule("a", "b")])
    assert not doc.modified and not doc.undo_stack.can_undo and not doc.trash
