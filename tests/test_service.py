import json
import logging

import pytest

from markov_lab.core.markov import MarkovError, Rule, Status
from markov_lab.core.presets import get_preset
from markov_lab.core.serialization import ProjectFormatError, load_project
from markov_lab.logs import setup_logging


def test_run_records_history(service):
    service.apply_preset(get_preset("unary_sum"))
    result = service.run()
    assert result.output == "11111"
    runs = service.storage.list_runs()
    assert runs[0].output_text == "11111" and runs[0].status == Status.FINISHED.value


def test_run_with_wrong_alphabet_raises_and_logs(service):
    service.apply_preset(get_preset("unary_sum"))
    service.document.input_text = "1+x"
    with pytest.raises(MarkovError):
        service.run()
    assert service.storage.list_runs() == []


def test_save_open_roundtrip_through_db(service):
    service.apply_preset(get_preset("reverse"))
    aid = service.save_to_db("Реверс")
    service.new_document()
    service.open_from_db(aid)
    assert service.document.name == "Реверс"
    assert len(service.document.rules) == 11
    assert service.current_algorithm_id == aid


def test_labels_require_saved_algorithm(service):
    with pytest.raises(ValueError):
        service.add_label("x")


def test_label_flow(service):
    service.apply_preset(get_preset("unary_sum"))
    aid = service.save_to_db("Сумма")
    service.add_label("унарные")
    assert service.storage.get_algorithm(aid).labels == ["унарные"]
    service.remove_label("унарные")
    assert service.storage.get_algorithm(aid).labels == []


def test_delete_and_restore_algorithm(service):
    service.apply_preset(get_preset("unary_sum"))
    aid = service.save_to_db("Сумма")
    assert service.delete_from_db(aid)
    assert service.current_algorithm_id is None
    assert service.restore_deleted_from_db().name == "Сумма"


def test_open_missing_algorithm_raises(service):
    with pytest.raises(KeyError):
        service.open_from_db(999)


def test_json_export_import(service, tmp_path):
    service.apply_preset(get_preset("binary_inc"))
    path = tmp_path / "p.json"
    service.export_json(path)
    service.new_document()
    service.import_json(path)
    assert service.document.name == get_preset("binary_inc").title
    assert len(service.document.rules) == 7


def test_json_invalid_file(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(ProjectFormatError):
        load_project(bad)
    other = tmp_path / "other.json"
    other.write_text(json.dumps({"format": "x"}), encoding="utf-8")
    with pytest.raises(ProjectFormatError):
        load_project(other)


def test_session_is_restored(service):
    service.apply_preset(get_preset("remove_spaces"))
    service.document.add_rule(Rule("q", "w"))
    service.save_session()
    service.new_document()
    assert service.restore_session()
    assert service.document.name == get_preset("remove_spaces").title
    assert service.document.rules[-1] == Rule("q", "w")


def test_restore_session_when_empty_or_corrupted(service):
    assert not service.restore_session()
    service.storage.set_setting("last_session", "{broken")
    assert not service.restore_session()


def test_logging_writes_file_and_database(tmp_path, storage):
    log_file = tmp_path / "logs" / "app.log"
    log_file.parent.mkdir()
    setup_logging(log_file, storage, console=False)
    logging.getLogger("markov_lab.test").info("тестовое событие")
    for handler in logging.getLogger("markov_lab").handlers:
        handler.flush()
    assert "тестовое событие" in log_file.read_text(encoding="utf-8")
    assert any("тестовое событие" in e.message for e in storage.list_events())


def test_debug_messages_not_stored_in_database(tmp_path, storage):
    setup_logging(tmp_path / "a.log", storage, console=False)
    logging.getLogger("markov_lab.test").debug("отладка")
    assert not any("отладка" in e.message for e in storage.list_events())


def test_service_actions_create_events(tmp_path, service):
    setup_logging(tmp_path / "a.log", service.storage, console=False)
    service.apply_preset(get_preset("unary_sum"))
    service.run()
    messages = " ".join(e.message for e in service.storage.list_events())
    assert "Запуск" in messages and "Загружен пример" in messages
