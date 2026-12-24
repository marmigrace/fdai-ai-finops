from pathlib import Path

import pytest

from conftest import usage
from fdai_finops.errors import IngestConflictError, StaleStoreError
from fdai_finops.store import Store


def test_exact_duplicate_is_ignored_and_counted() -> None:
    store = Store()
    stats = store.ingest("usage", "event_id", [usage("u1"), usage("u1"), usage("u2")], "f")
    assert (stats.new, stats.duplicates) == (2, 1)
    assert [r.source_id for r in store.records("usage")] == ["u1", "u2"]


def test_same_id_different_content_fails_loudly() -> None:
    store = Store()
    store.ingest("usage", "event_id", [usage("u1")], "f")
    with pytest.raises(IngestConflictError):
        store.ingest("usage", "event_id", [usage("u1", input_tokens=5)], "g")
    assert store.records("usage")[0].data["input_tokens"] == 1_000_000  # raw never overwritten


def test_missing_source_id_fails() -> None:
    with pytest.raises(IngestConflictError):
        Store().ingest("usage", "event_id", [{"model": "m"}], "f")


def test_unknown_kind_rejected() -> None:
    with pytest.raises(ValueError):
        Store().ingest("nope", "id", [], "f")


def test_rerun_on_a_file_store_is_idempotent(tmp_path: Path) -> None:
    path = str(tmp_path / "s.duckdb")
    first = Store(path)
    first.ingest("usage", "event_id", [usage("u1")], "f")
    first.close()
    second = Store(path)
    stats = second.ingest("usage", "event_id", [usage("u1")], "f")
    assert (stats.new, stats.duplicates) == (0, 1)
    assert len(second.records("usage")) == 1
    assert second.records("usage")[0].content_hash == second.records("usage")[0].content_hash


def test_transaction_rolls_back_everything_on_error(tmp_path: Path) -> None:
    store = Store(str(tmp_path / "s.duckdb"))
    store.ingest("usage", "event_id", [usage("u1")], "f")
    with pytest.raises(IngestConflictError), store.transaction():
        store.ingest("usage", "event_id", [usage("u2")], "f")
        store.ingest("usage", "event_id", [usage("u1", input_tokens=7)], "f")
    assert [r.source_id for r in store.records("usage")] == ["u1"]


def test_error_messages_name_file_and_index_not_contents() -> None:
    store = Store()
    store.ingest("usage", "event_id", [usage("u1", team_id="secret-team")], "f.jsonl")
    with pytest.raises(IngestConflictError) as info:
        store.ingest("usage", "event_id", [usage("u1", team_id="other-secret")], "f.jsonl")
    text = str(info.value)
    assert "f.jsonl[0]" in text and "secret" not in text
    with pytest.raises(IngestConflictError) as info2:
        store.ingest("usage", "event_id", [{"model": "private-model"}], "f.jsonl")
    assert "private" not in str(info2.value)


def test_db_file_is_pinned_to_one_set_of_inputs(tmp_path: Path) -> None:
    path = str(tmp_path / "s.duckdb")
    first = Store(path)
    first.bind_inputs("aaa")
    first.bind_inputs("aaa")  # same inputs: fine
    first.close()
    with pytest.raises(StaleStoreError):
        Store(path).bind_inputs("bbb")
