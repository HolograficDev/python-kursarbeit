import pytest

from markov_lab.storage.database import Storage


def test_save_and_get_algorithm(storage):
    aid = storage.save_algorithm("Сумма", "+ -> ε", "11+1", "описание", "1+")
    rec = storage.get_algorithm(aid)
    assert rec.name == "Сумма" and rec.rules_text == "+ -> ε"
    assert rec.input_text == "11+1" and rec.alphabet == "1+"


def test_save_with_same_name_updates_instead_of_duplicating(storage):
    first = storage.save_algorithm("A", "a -> b")
    second = storage.save_algorithm("A", "a -> c")
    assert first == second
    assert len(storage.list_algorithms()) == 1
    assert storage.get_algorithm(first).rules_text == "a -> c"


def test_labels_add_list_filter_remove(storage):
    a = storage.save_algorithm("A", "a -> b")
    b = storage.save_algorithm("B", "b -> c")
    storage.add_label(a, "учебные")
    storage.add_label(a, "числа")
    storage.add_label(b, "учебные")
    assert storage.get_algorithm(a).labels == ["учебные", "числа"]
    assert [r.name for r in storage.list_algorithms("числа")] == ["A"]
    assert storage.list_labels() == ["учебные", "числа"]
    storage.remove_label(a, "числа")
    assert storage.get_algorithm(a).labels == ["учебные"]


def test_duplicate_label_is_ignored(storage):
    a = storage.save_algorithm("A", "a -> b")
    storage.add_label(a, "x")
    storage.add_label(a, "x")
    assert storage.get_algorithm(a).labels == ["x"]


def test_empty_label_rejected(storage):
    a = storage.save_algorithm("A", "a -> b")
    with pytest.raises(ValueError):
        storage.add_label(a, "   ")


def test_soft_delete_hides_and_restore_returns(storage):
    a = storage.save_algorithm("A", "a -> b")
    assert storage.delete_algorithm(a)
    assert storage.list_algorithms() == [] and storage.get_algorithm(a) is None
    assert storage.count_deleted() == 1
    restored = storage.restore_last_deleted()
    assert restored.id == a and len(storage.list_algorithms()) == 1


def test_restore_returns_most_recently_deleted(storage):
    a = storage.save_algorithm("A", "a -> b")
    b = storage.save_algorithm("B", "b -> c")
    storage.delete_algorithm(a)
    storage.delete_algorithm(b)
    assert storage.restore_last_deleted().name == "B"
    assert storage.restore_last_deleted().name == "A"
    assert storage.restore_last_deleted() is None


def test_delete_twice_returns_false(storage):
    a = storage.save_algorithm("A", "a -> b")
    assert storage.delete_algorithm(a)
    assert not storage.delete_algorithm(a)


def test_saving_deleted_name_revives_record(storage):
    a = storage.save_algorithm("A", "a -> b")
    storage.delete_algorithm(a)
    again = storage.save_algorithm("A", "a -> z")
    assert again == a and storage.get_algorithm(a).rules_text == "a -> z"


def test_runs_are_listed_newest_first(storage):
    storage.add_run("t", "a", "b", 1, "finished", 0.5)
    storage.add_run("t", "c", "d", 2, "terminated", 0.7)
    runs = storage.list_runs()
    assert [r.input_text for r in runs] == ["c", "a"]
    assert storage.clear_runs() == 2 and storage.list_runs() == []


def test_run_keeps_history_after_algorithm_deleted_physically(storage):
    a = storage.save_algorithm("A", "a -> b")
    storage.add_run("t", "a", "b", 1, "finished", 0.1, algorithm_id=a)
    storage._conn.execute("DELETE FROM algorithms WHERE id=?", (a,))
    assert storage.list_runs()[0].algorithm_id is None


def test_events_and_settings(storage):
    storage.add_event("INFO", "x", "hello")
    assert storage.list_events()[0].message == "hello"
    assert storage.get_setting("k", "def") == "def"
    storage.set_setting("k", "v1")
    storage.set_setting("k", "v2")
    assert storage.get_setting("k") == "v2"


def test_data_persists_between_connections(tmp_path):
    path = tmp_path / "sub" / "db.sqlite3"
    first = Storage(path)
    first.save_algorithm("Persist", "a -> b")
    first.close()
    second = Storage(path)
    assert [r.name for r in second.list_algorithms()] == ["Persist"]
    second.close()
