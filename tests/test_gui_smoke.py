import os
import time

import pytest

pytest.importorskip("PyQt6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from markov_lab.core.markov import Rule
from markov_lab.core.presets import get_preset
from markov_lab.gui.main_window import MainWindow


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    yield instance


@pytest.fixture
def window(app, service):
    service.apply_preset(get_preset("unary_sum"))
    win = MainWindow(service)
    yield win
    win._timer.stop()
    win.close()


def wait_until(app, predicate, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_window_shows_preset_rules(window):
    assert window.tableRules.rowCount() == 1
    assert window.lineInput.text() == "111+11"


def test_run_and_step_back(app, window):
    window.on_run()
    assert wait_until(app, lambda: window.player is not None)
    assert window.player.current_word == "11111"
    window.on_step_back()
    assert window.player.current_word == "11111"
    window.on_reset()
    assert window.player.current_word == "111+11"


def test_add_delete_restore_rule(window):
    window.on_add_rule()
    assert window.tableRules.rowCount() == 2
    window.tableRules.selectRow(1)
    window.on_delete_rule()
    assert window.tableRules.rowCount() == 1
    window.on_restore_rule()
    assert window.tableRules.rowCount() == 2


def test_undo_redo_from_menu_handlers(window):
    window.on_add_rule()
    window.on_undo()
    assert window.tableRules.rowCount() == 1
    window.on_redo()
    assert window.tableRules.rowCount() == 2


def test_editing_cell_updates_document(window):
    window.tableRules.item(0, 1).setText("ε")
    assert window.doc.rules[0] == Rule("+", "", False)


def test_theme_toggle(window):
    window.actionToggleTheme.setChecked(False)
    assert window.storage.get_setting("theme") == "light"


def test_save_to_db_through_service_updates_library(window):
    window.service.save_to_db("Тест")
    window.refresh_library()
    assert window.listAlgorithms.count() == 1
