import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from markov_lab.config import resource_path
from markov_lab.core.markov import Rule, run
from markov_lab.gui.render import describe_step, render_word_html
from markov_lab.gui.theme import DARK, LIGHT, build_stylesheet

GUI_SOURCES = ["main_window.py", "worker.py", "animations.py"]
REQUIRED_WIDGETS = {
    "comboPreset", "labelDocName", "tableRules", "btnAddRule", "btnDeleteRule",
    "btnRestoreRule", "btnUp", "btnDown", "btnClearRules", "lineInput", "spinMaxSteps",
    "btnRun", "btnReset", "btnStepBack", "btnStep", "btnPlay", "sliderSpeed", "textWord",
    "progressSteps", "labelStatus", "tabWidget", "tableTrace", "comboLabelFilter",
    "listAlgorithms", "lineLabel", "btnAddLabel", "btnRemoveLabel", "btnOpenAlgorithm",
    "btnDeleteAlgorithm", "btnRestoreAlgorithm", "tableHistory", "btnClearHistory",
    "tableLog", "statusbar", "menubar",
}
REQUIRED_ACTIONS = {
    "actionNew", "actionSaveDb", "actionImport", "actionExport", "actionQuit",
    "actionUndo", "actionRedo", "actionRestoreRule", "actionRun", "actionStep",
    "actionPlay", "actionToggleTheme", "actionAbout",
}


def _ui_names(tag):
    root = ET.parse(resource_path("main_window.ui")).getroot()
    return {el.get("name") for el in root.iter(tag)}


def test_ui_file_is_well_formed_and_has_required_widgets():
    assert REQUIRED_WIDGETS <= _ui_names("widget")


def test_ui_file_has_required_actions():
    assert REQUIRED_ACTIONS <= _ui_names("action")


def test_every_addaction_refers_to_existing_action_or_menu():
    root = ET.parse(resource_path("main_window.ui")).getroot()
    known = _ui_names("action") | _ui_names("widget") | {"separator"}
    for el in root.iter("addaction"):
        assert el.get("name") in known


def test_widgets_used_in_python_exist_in_ui():
    import re
    source = (Path(__file__).parent.parent / "markov_lab" / "gui" / "main_window.py").read_text(encoding="utf-8")
    used = set(re.findall(r"self\.((?:btn|table|line|combo|spin|slider|text|progress|label|list|tab)[A-Za-z]+)\b", source))
    ui = _ui_names("widget")
    missing = {name for name in used if name not in ui and not name.startswith(("labelStatus_",))}
    methods = {n for n in missing if re.search(rf"def {n}\b", source)}
    assert not (missing - methods), missing - methods


def test_actions_used_in_python_exist_in_ui():
    import re
    source = (Path(__file__).parent.parent / "markov_lab" / "gui" / "main_window.py").read_text(encoding="utf-8")
    used = set(re.findall(r"self\.(action[A-Z][A-Za-z]+)", source))
    assert used <= _ui_names("action")


@pytest.mark.parametrize("name", GUI_SOURCES + ["render.py", "theme.py"])
def test_gui_sources_compile(name):
    path = Path(__file__).parent.parent / "markov_lab" / "gui" / name
    compile(path.read_text(encoding="utf-8"), str(path), "exec")


@pytest.mark.parametrize("dark", [True, False])
def test_stylesheet_has_no_unresolved_placeholders(dark):
    css = build_stylesheet(dark)
    assert "$" not in css and "QPushButton" in css


def test_palettes_have_same_keys():
    assert DARK.keys() == LIGHT.keys()


def test_render_marks_replacement_and_escapes_html():
    step = run([Rule("b", "<X>", True)], "abc").steps[0]
    html = render_word_html(step.after, step, "92, 214, 140", 0.5)
    assert "&lt;X&gt;" in html and "rgba(92, 214, 140, 0.50)" in html


def test_render_empty_word_placeholder():
    assert "пустое слово" in render_word_html("", None, "0, 0, 0")


def test_describe_step_mentions_rule_number():
    step = run([Rule("a", "", True)], "a").steps[0]
    text = describe_step(step, 1)
    assert "правило №1" in text and "ε" in text
