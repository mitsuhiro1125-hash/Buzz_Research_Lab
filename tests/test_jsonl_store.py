from __future__ import annotations

import pytest

from sns_buzz_lab.jsonl_store import (
    JsonlStoreError,
    append_record,
    atomic_write,
    find_by_id,
    read_records,
    record_exists,
    update_record,
)


def test_append_and_read(tmp_path):
    path = tmp_path / "store.jsonl"
    append_record(path, {"id": "A-1", "value": 1}, id_field="id")
    append_record(path, {"id": "A-2", "value": 2}, id_field="id")

    records = read_records(path)
    assert [r["id"] for r in records] == ["A-1", "A-2"]


def test_find_by_id(tmp_path):
    path = tmp_path / "store.jsonl"
    append_record(path, {"id": "A-1", "value": 1}, id_field="id")
    append_record(path, {"id": "A-2", "value": 2}, id_field="id")

    found = find_by_id(path, "id", "A-2")
    assert found == {"id": "A-2", "value": 2}
    assert find_by_id(path, "id", "A-999") is None


def test_record_exists(tmp_path):
    path = tmp_path / "store.jsonl"
    append_record(path, {"id": "A-1"}, id_field="id")
    assert record_exists(path, "id", "A-1") is True
    assert record_exists(path, "id", "A-2") is False


def test_duplicate_id_rejected(tmp_path):
    path = tmp_path / "store.jsonl"
    append_record(path, {"id": "A-1", "value": 1}, id_field="id")
    with pytest.raises(JsonlStoreError):
        append_record(path, {"id": "A-1", "value": 2}, id_field="id")
    # the original record must survive untouched
    assert read_records(path) == [{"id": "A-1", "value": 1}]


def test_broken_jsonl_line_raises(tmp_path):
    path = tmp_path / "store.jsonl"
    path.write_text('{"id": "A-1"}\nNOT VALID JSON\n{"id": "A-2"}\n', encoding="utf-8")
    with pytest.raises(JsonlStoreError):
        read_records(path)


def test_atomic_write_refuses_invalid_and_leaves_original_intact(tmp_path):
    path = tmp_path / "store.jsonl"
    atomic_write(path, [{"id": "A-1"}])

    class NotSerializable:
        pass

    with pytest.raises(TypeError):
        atomic_write(path, [{"id": "A-2", "bad": NotSerializable()}])

    # original content must still be readable — a failed write must not corrupt the file
    assert read_records(path) == [{"id": "A-1"}]
    # no leftover temp files
    leftovers = list(tmp_path.glob(".*.tmp"))
    assert leftovers == []


def test_update_record_rewrites_matching_record_only(tmp_path):
    path = tmp_path / "store.jsonl"
    append_record(path, {"id": "A-1", "value": 1}, id_field="id")
    append_record(path, {"id": "A-2", "value": 2}, id_field="id")

    updated = update_record(path, "id", "A-1", lambda r: {**r, "value": 100})
    assert updated is True
    records = {r["id"]: r["value"] for r in read_records(path)}
    assert records == {"A-1": 100, "A-2": 2}

    assert update_record(path, "id", "A-999", lambda r: r) is False


def test_read_records_missing_file_returns_empty(tmp_path):
    path = tmp_path / "does_not_exist.jsonl"
    assert read_records(path) == []
