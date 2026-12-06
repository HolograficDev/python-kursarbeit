from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from PyQt6 import uic
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QCloseEvent
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHeaderView,
    QInputDialog,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
)

from .. import APP_NAME, APP_VERSION
from ..config import resource_path
from ..core.markov import MarkovError, Rule, RunResult, side_to_text, text_to_side
from ..core.player import Player
from ..core.presets import PRESETS, get_preset
from ..services import AppService
from .animations import HighlightFader, animate_progress, fade_in
from .render import describe_step, render_word_html
from .theme import build_stylesheet, palette
from .worker import RunWorker

log = logging.getLogger("markov_lab.gui")

TRACE_LIMIT = 5000
PROGRESS_SCALE = 1000


class MainWindow(QMainWindow):
    def __init__(self, service: AppService) -> None:
        super().__init__()
        uic.loadUi(str(resource_path("main_window.ui")), self)
        self.service = service
        self.doc = service.document
        self.storage = service.storage
        self.player: Optional[Player] = None
        self._worker: Optional[RunWorker] = None
        self._syncing = False
        self._from_table = False
        self._highlight_alpha = 1.0
        self._dark = self.storage.get_setting("theme", "dark") == "dark"

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.on_tick)
        self._fader = HighlightFader(self, self.on_highlight)

        self._configure_tables()
        self._fill_presets()
        self._connect_signals()

        self.actionToggleTheme.setChecked(self._dark)
        self._apply_theme()
        self.doc.subscribe(self.on_document_changed)
        self.on_document_changed()
        self.refresh_library()
        self.refresh_history()
        self.refresh_log()
        self.statusbar.showMessage("Готово к работе")
        self._fade = fade_in(self)

    def _configure_tables(self) -> None:
        stretch = QHeaderView.ResizeMode.Stretch
        fit = QHeaderView.ResizeMode.ResizeToContents
        rules = self.tableRules.horizontalHeader()
        rules.setSectionResizeMode(0, stretch)
        rules.setSectionResizeMode(1, stretch)
        rules.setSectionResizeMode(2, fit)
        trace = self.tableTrace.horizontalHeader()
        trace.setSectionResizeMode(0, fit)
        trace.setSectionResizeMode(1, stretch)
        trace.setSectionResizeMode(2, fit)
        trace.setSectionResizeMode(3, stretch)
        trace.setSectionResizeMode(4, stretch)
        history = self.tableHistory.horizontalHeader()
        for column in (0, 4, 5, 6):
            history.setSectionResizeMode(column, fit)
        for column in (1, 2, 3):
            history.setSectionResizeMode(column, stretch)
        log_header = self.tableLog.horizontalHeader()
        log_header.setSectionResizeMode(0, fit)
        log_header.setSectionResizeMode(1, fit)
        log_header.setSectionResizeMode(2, stretch)

    def _fill_presets(self) -> None:
        self.comboPreset.addItem("— выберите пример —", None)
        for preset in PRESETS:
            self.comboPreset.addItem(preset.title, preset.key)

    def _connect_signals(self) -> None:
        self.comboPreset.activated.connect(self.on_preset_chosen)
        self.btnAddRule.clicked.connect(self.on_add_rule)
        self.btnDeleteRule.clicked.connect(self.on_delete_rule)
        self.btnRestoreRule.clicked.connect(self.on_restore_rule)
        self.btnUp.clicked.connect(self.on_move_up)
        self.btnDown.clicked.connect(self.on_move_down)
        self.btnClearRules.clicked.connect(self.on_clear_rules)
        self.tableRules.itemChanged.connect(self.on_rule_item_changed)
        self.lineInput.editingFinished.connect(self.on_input_finished)
        self.btnRun.clicked.connect(self.on_run)
        self.btnReset.clicked.connect(self.on_reset)
        self.btnStepBack.clicked.connect(self.on_step_back)
        self.btnStep.clicked.connect(self.on_step)
        self.btnPlay.clicked.connect(self.on_play)
        self.sliderSpeed.valueChanged.connect(self.on_speed_changed)
        self.tableTrace.itemSelectionChanged.connect(self.on_trace_selected)
        self.comboLabelFilter.activated.connect(self.refresh_library)
        self.listAlgorithms.itemDoubleClicked.connect(self.on_open_algorithm)
        self.btnOpenAlgorithm.clicked.connect(self.on_open_algorithm)
        self.btnDeleteAlgorithm.clicked.connect(self.on_delete_algorithm)
        self.btnRestoreAlgorithm.clicked.connect(self.on_restore_algorithm)
        self.btnAddLabel.clicked.connect(self.on_add_label)
        self.btnRemoveLabel.clicked.connect(self.on_remove_label)
        self.btnClearHistory.clicked.connect(self.on_clear_history)
        self.tabWidget.currentChanged.connect(self.on_tab_changed)
        self.actionNew.triggered.connect(self.on_new)
        self.actionSaveDb.triggered.connect(self.on_save_db)
        self.actionImport.triggered.connect(self.on_import)
        self.actionExport.triggered.connect(self.on_export)
        self.actionQuit.triggered.connect(self.close)
        self.actionUndo.triggered.connect(self.on_undo)
        self.actionRedo.triggered.connect(self.on_redo)
        self.actionRestoreRule.triggered.connect(self.on_restore_rule)
        self.actionRun.triggered.connect(self.on_run)
        self.actionStep.triggered.connect(self.on_step)
        self.actionPlay.triggered.connect(self.on_play)
        self.actionToggleTheme.toggled.connect(self.on_theme_toggled)
        self.actionAbout.triggered.connect(self.on_about)

    def _apply_theme(self) -> None:
        QApplication.instance().setStyleSheet(build_stylesheet(self._dark))
        self.update_word_view()

    def on_theme_toggled(self, checked: bool) -> None:
        self._dark = bool(checked)
        self.storage.set_setting("theme", "dark" if self._dark else "light")
        self._apply_theme()
        log.info("Тема оформления: %s", "тёмная" if self._dark else "светлая")

    def on_document_changed(self) -> None:
        self.reset_player()
        self.update_title()
        self.update_actions()
        if self._from_table:
            return
        self.fill_rules_table()
        if self.lineInput.text() != self.doc.input_text:
            self.lineInput.setText(self.doc.input_text)
        self.labelDocName.setText(self.doc.name)
        self.update_word_view()

    def update_title(self) -> None:
        mark = " *" if self.doc.modified else ""
        self.setWindowTitle(f"{self.doc.name}{mark} — {APP_NAME}")
        self.labelDocName.setText(self.doc.name)

    def update_actions(self) -> None:
        stack = self.doc.undo_stack
        self.actionUndo.setEnabled(stack.can_undo)
        self.actionUndo.setText(f"Отменить: {stack.undo_text}" if stack.can_undo else "Отменить")
        self.actionRedo.setEnabled(stack.can_redo)
        self.actionRedo.setText(f"Повторить: {stack.redo_text}" if stack.can_redo else "Повторить")
        has_trash = bool(self.doc.trash)
        self.actionRestoreRule.setEnabled(has_trash)
        self.btnRestoreRule.setEnabled(has_trash)

    def fill_rules_table(self) -> None:
        table: QTableWidget = self.tableRules
        self._syncing = True
        try:
            table.setRowCount(len(self.doc.rules))
            for row, rule in enumerate(self.doc.rules):
                table.setItem(row, 0, QTableWidgetItem(side_to_text(rule.pattern)))
                table.setItem(row, 1, QTableWidgetItem(side_to_text(rule.replacement)))
                flag = QTableWidgetItem()
                flag.setFlags(
                    Qt.ItemFlag.ItemIsUserCheckable
                    | Qt.ItemFlag.ItemIsEnabled
                    | Qt.ItemFlag.ItemIsSelectable
                )
                flag.setCheckState(
                    Qt.CheckState.Checked if rule.terminal else Qt.CheckState.Unchecked
                )
                table.setItem(row, 2, flag)
        finally:
            self._syncing = False

    def on_preset_chosen(self, index: int) -> None:
        key = self.comboPreset.itemData(index)
        if key is None:
            return
        self.service.apply_preset(get_preset(key))
        self.comboPreset.setCurrentIndex(0)
        self.statusbar.showMessage("Пример загружен", 4000)
        self.refresh_log()

    def on_rule_item_changed(self, item: QTableWidgetItem) -> None:
        if self._syncing:
            return
        row = item.row()
        pattern_item = self.tableRules.item(row, 0)
        replacement_item = self.tableRules.item(row, 1)
        flag_item = self.tableRules.item(row, 2)
        if pattern_item is None or replacement_item is None or flag_item is None:
            return
        rule = Rule(
            text_to_side(pattern_item.text()),
            text_to_side(replacement_item.text()),
            flag_item.checkState() == Qt.CheckState.Checked,
        )
        self._from_table = True
        try:
            self.doc.edit_rule(row, rule)
        finally:
            self._from_table = False

    def on_input_finished(self) -> None:
        self.doc.set_input(self.lineInput.text())

    def on_add_rule(self, *_: object) -> None:
        self.doc.add_rule(Rule("a", "b", False))
        row = len(self.doc.rules) - 1
        self.tableRules.selectRow(row)
        self.tableRules.editItem(self.tableRules.item(row, 0))

    def on_delete_rule(self, *_: object) -> None:
        row = self.tableRules.currentRow()
        if row < 0 or row >= len(self.doc.rules):
            self.statusbar.showMessage("Выберите правило для удаления", 4000)
            return
        self.doc.remove_rule(row)
        self.statusbar.showMessage("Правило удалено. Ctrl+Shift+Z — вернуть", 6000)

    def on_restore_rule(self, *_: object) -> None:
        rule = self.doc.restore_last_deleted()
        if rule is None:
            self.statusbar.showMessage("Нет удалённых правил", 4000)
        else:
            self.statusbar.showMessage("Правило возвращено", 4000)

    def on_move_up(self, *_: object) -> None:
        self.move_selected(-1)

    def on_move_down(self, *_: object) -> None:
        self.move_selected(1)

    def move_selected(self, offset: int) -> None:
        row = self.tableRules.currentRow()
        if row >= 0 and self.doc.move_rule(row, offset):
            self.tableRules.selectRow(row + offset)

    def on_clear_rules(self, *_: object) -> None:
        if not self.doc.rules:
            return
        answer = QMessageBox.question(
            self, APP_NAME, "Удалить все правила? Действие можно отменить (Ctrl+Z)."
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.doc.clear_rules()

    def on_undo(self, *_: object) -> None:
        command = self.doc.undo()
        if command is not None:
            self.statusbar.showMessage(f"Отменено: {command.description}", 4000)

    def on_redo(self, *_: object) -> None:
        command = self.doc.redo()
        if command is not None:
            self.statusbar.showMessage(f"Повторено: {command.description}", 4000)

    def on_new(self, *_: object) -> None:
        self.service.new_document()

    def reset_player(self) -> None:
        self._timer.stop()
        self._fader.stop()
        self.btnPlay.setText("Воспроизвести")
        self.player = None
        self.tableTrace.setRowCount(0)
        self.progressSteps.setValue(0)
        self.labelStatus.setText("Готово к работе")
        self.update_buttons()

    def update_buttons(self) -> None:
        player = self.player
        self.btnReset.setEnabled(player is not None and not player.at_start)
        self.btnStepBack.setEnabled(player is not None and not player.at_start)
        self.btnStep.setEnabled(player is not None and not player.at_end)
        self.btnPlay.setEnabled(player is not None and player.total > 0)

    def on_run(self, *_: object) -> None:
        if self._worker is not None:
            return
        self.doc.set_input(self.lineInput.text())
        self.btnRun.setEnabled(False)
        self.labelStatus.setText("Выполнение…")
        worker = RunWorker(self.service, self.spinMaxSteps.value(), self)
        worker.succeeded.connect(self.on_run_succeeded)
        worker.failed.connect(self.on_run_failed)
        worker.finished.connect(self.on_worker_finished)
        self._worker = worker
        worker.start()

    def on_worker_finished(self) -> None:
        worker, self._worker = self._worker, None
        self.btnRun.setEnabled(True)
        if worker is not None:
            worker.deleteLater()

    def on_run_failed(self, message: str) -> None:
        self.labelStatus.setText(message)
        self.refresh_log()
        QMessageBox.warning(self, APP_NAME, message)

    def on_run_succeeded(self, result: RunResult) -> None:
        self.player = Player(result)
        self.player.to_end()
        self.fill_trace(result)
        output = result.output if result.output else "ε"
        self.labelStatus.setText(
            f"{result.status_title}. Шагов: {result.steps_count}. Результат: «{output}»"
        )
        self.update_word_view(animate=True)
        self.refresh_history()
        self.refresh_log()

    def fill_trace(self, result: RunResult) -> None:
        table = self.tableTrace
        table.blockSignals(True)
        try:
            shown = result.steps[:TRACE_LIMIT]
            table.setRowCount(len(shown))
            for row, step in enumerate(shown):
                old = side_to_text(step.pattern)
                new = side_to_text(step.replacement)
                cells = (
                    str(step.number),
                    f"№{step.rule_index + 1}: {old} → {new}",
                    str(step.position + 1),
                    step.before or "ε",
                    step.after or "ε",
                )
                for column, text in enumerate(cells):
                    table.setItem(row, column, QTableWidgetItem(text))
        finally:
            table.blockSignals(False)

    def on_reset(self, *_: object) -> None:
        if self.player is not None:
            self._timer.stop()
            self.btnPlay.setText("Воспроизвести")
            self.player.reset()
            self.update_word_view()

    def on_step(self, *_: object) -> None:
        if self.player is None:
            self.statusbar.showMessage("Сначала выполните алгоритм (F5)", 4000)
            return
        if self.player.forward() is None:
            self._timer.stop()
            self.btnPlay.setText("Воспроизвести")
        self.update_word_view(animate=True)

    def on_step_back(self, *_: object) -> None:
        if self.player is not None and self.player.backward() is not None:
            self.update_word_view(animate=True)

    def on_play(self, *_: object) -> None:
        if self.player is None:
            self.statusbar.showMessage("Сначала выполните алгоритм (F5)", 4000)
            return
        if self._timer.isActive():
            self._timer.stop()
            self.btnPlay.setText("Воспроизвести")
            return
        if self.player.at_end:
            self.player.reset()
            self.update_word_view()
        self._timer.start(self.play_interval())
        self.btnPlay.setText("Пауза")

    def play_interval(self) -> int:
        return 1100 - self.sliderSpeed.value() * 100

    def on_speed_changed(self, *_: object) -> None:
        if self._timer.isActive():
            self._timer.setInterval(self.play_interval())

    def on_tick(self) -> None:
        if self.player is None or self.player.at_end:
            self._timer.stop()
            self.btnPlay.setText("Воспроизвести")
            return
        self.on_step()
        if self.player.at_end:
            self._timer.stop()
            self.btnPlay.setText("Воспроизвести")

    def on_trace_selected(self) -> None:
        row = self.tableTrace.currentRow()
        if self.player is not None and row >= 0:
            self._timer.stop()
            self.btnPlay.setText("Воспроизвести")
            self.player.seek(row + 1)
            self.update_word_view(animate=True, select_row=False)

    def on_highlight(self, value: float) -> None:
        self._highlight_alpha = value
        self.render_word()

    def render_word(self) -> None:
        player = self.player
        if player is None:
            word, step = self.doc.input_text, None
        else:
            word, step = player.current_word, player.current_step
        rgb = palette(self._dark)["mark_after"]
        alpha = self._highlight_alpha if step is not None else 1.0
        self.textWord.setHtml(render_word_html(word, step, rgb, alpha))

    def update_word_view(self, animate: bool = False, select_row: bool = True) -> None:
        player = self.player
        self._highlight_alpha = 1.0
        self.render_word()
        if animate and player is not None and player.current_step is not None:
            self._fader.restart()
        if player is not None:
            animate_progress(self.progressSteps, int(player.progress * PROGRESS_SCALE))
            step = player.current_step
            if step is None:
                self.statusbar.showMessage("Начальное слово", 3000)
            else:
                self.statusbar.showMessage(describe_step(step, player.total))
            if select_row:
                self.select_trace_row(player.index - 1)
        self.update_buttons()

    def select_trace_row(self, row: int) -> None:
        table = self.tableTrace
        table.blockSignals(True)
        try:
            if 0 <= row < table.rowCount():
                table.selectRow(row)
                item = table.item(row, 0)
                if item is not None:
                    table.scrollToItem(item)
            else:
                table.clearSelection()
        finally:
            table.blockSignals(False)

    def current_algorithm_item_id(self) -> Optional[int]:
        item = self.listAlgorithms.currentItem()
        if item is None:
            return None
        return int(item.data(Qt.ItemDataRole.UserRole))

    def refresh_library(self, *_: object) -> None:
        selected_label = self.comboLabelFilter.currentData()
        self.comboLabelFilter.blockSignals(True)
        self.comboLabelFilter.clear()
        self.comboLabelFilter.addItem("Все метки", None)
        for label in self.storage.list_labels():
            self.comboLabelFilter.addItem(label, label)
        index = self.comboLabelFilter.findData(selected_label)
        self.comboLabelFilter.setCurrentIndex(index if index >= 0 else 0)
        self.comboLabelFilter.blockSignals(False)
        self.listAlgorithms.clear()
        for record in self.storage.list_algorithms(self.comboLabelFilter.currentData()):
            suffix = f"   [{', '.join(record.labels)}]" if record.labels else ""
            item = QListWidgetItem(f"{record.name}{suffix}")
            item.setData(Qt.ItemDataRole.UserRole, record.id)
            self.listAlgorithms.addItem(item)
            if record.id == self.service.current_algorithm_id:
                self.listAlgorithms.setCurrentItem(item)

    def on_open_algorithm(self, *_: object) -> None:
        algorithm_id = self.current_algorithm_item_id()
        if algorithm_id is None:
            self.statusbar.showMessage("Выберите алгоритм в списке", 4000)
            return
        try:
            self.service.open_from_db(algorithm_id)
        except KeyError as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))
        self.refresh_log()

    def on_delete_algorithm(self, *_: object) -> None:
        algorithm_id = self.current_algorithm_item_id()
        if algorithm_id is None:
            self.statusbar.showMessage("Выберите алгоритм в списке", 4000)
            return
        answer = QMessageBox.question(
            self, APP_NAME, "Переместить алгоритм в корзину? Его можно вернуть кнопкой ниже."
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.service.delete_from_db(algorithm_id)
            self.refresh_library()
            self.refresh_log()

    def on_restore_algorithm(self, *_: object) -> None:
        record = self.service.restore_deleted_from_db()
        if record is None:
            self.statusbar.showMessage("Корзина пуста", 4000)
        else:
            self.statusbar.showMessage(f"Возвращён алгоритм «{record.name}»", 4000)
        self.refresh_library()
        self.refresh_log()

    def on_add_label(self, *_: object) -> None:
        try:
            self.service.add_label(self.lineLabel.text())
        except ValueError as exc:
            QMessageBox.information(self, APP_NAME, str(exc))
            return
        self.lineLabel.clear()
        self.refresh_library()
        self.refresh_log()

    def on_remove_label(self, *_: object) -> None:
        text = self.lineLabel.text().strip()
        if not text:
            self.statusbar.showMessage("Введите название метки, которую нужно снять", 4000)
            return
        self.service.remove_label(text)
        self.lineLabel.clear()
        self.refresh_library()
        self.refresh_log()

    def on_save_db(self, *_: object) -> None:
        name, accepted = QInputDialog.getText(
            self, "Сохранение в базу данных", "Название алгоритма:", text=self.doc.name
        )
        if not accepted or not name.strip():
            return
        self.doc.set_input(self.lineInput.text())
        self.service.save_to_db(name)
        self.update_title()
        self.refresh_library()
        self.refresh_log()
        self.statusbar.showMessage("Алгоритм сохранён в базе данных", 4000)

    def on_import(self, *_: object) -> None:
        path, _filter = QFileDialog.getOpenFileName(self, "Импорт проекта", "", "JSON (*.json)")
        if not path:
            return
        try:
            self.service.import_json(Path(path))
        except (MarkovError, OSError) as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))
        self.refresh_log()

    def on_export(self, *_: object) -> None:
        path, _filter = QFileDialog.getSaveFileName(
            self, "Экспорт проекта", f"{self.doc.name}.json", "JSON (*.json)"
        )
        if not path:
            return
        try:
            self.service.export_json(Path(path))
        except OSError as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))
        self.refresh_log()

    def refresh_history(self) -> None:
        table = self.tableHistory
        runs = self.storage.list_runs(200)
        table.setRowCount(len(runs))
        for row, run in enumerate(runs):
            cells = (
                run.created_at.replace("T", " ")[:19],
                run.title,
                run.input_text or "ε",
                run.output_text or "ε",
                str(run.steps),
                run.status,
                f"{run.duration_ms:.2f}",
            )
            for column, text in enumerate(cells):
                table.setItem(row, column, QTableWidgetItem(text))

    def on_clear_history(self, *_: object) -> None:
        answer = QMessageBox.question(self, APP_NAME, "Очистить историю запусков?")
        if answer == QMessageBox.StandardButton.Yes:
            removed = self.storage.clear_runs()
            log.info("История запусков очищена (%d записей)", removed)
            self.refresh_history()
            self.refresh_log()

    def refresh_log(self) -> None:
        table = self.tableLog
        events = self.storage.list_events(300)
        table.setRowCount(len(events))
        for row, event in enumerate(events):
            cells = (event.created_at.replace("T", " ")[:19], event.level, event.message)
            for column, text in enumerate(cells):
                table.setItem(row, column, QTableWidgetItem(text))

    def on_tab_changed(self, index: int) -> None:
        self.refresh_library()
        self.refresh_history()
        self.refresh_log()

    def on_about(self, *_: object) -> None:
        QMessageBox.about(
            self,
            f"О программе {APP_NAME}",
            f"{APP_NAME} {APP_VERSION}\n\nПриложение для работы с текстом при помощи "
            "нормальных алгорифмов Маркова.\nКурсовая работа по теории алгоритмов, тема №16.",
        )

    def closeEvent(self, event: QCloseEvent) -> None:
        self._timer.stop()
        if self._worker is not None:
            self._worker.wait(3000)
        self.doc.set_input(self.lineInput.text())
        self.service.save_session()
        log.info("Приложение закрыто")
        event.accept()
