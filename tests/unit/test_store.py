from pathlib import Path

import duckdb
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


def test_trailing_space_ids_are_the_same_record() -> None:
    store = Store()
    store.ingest("usage", "event_id", [usage("u-001")], "f")
    stats = store.ingest("usage", "event_id", [usage("u-001 ", team_id=" team-x ")], "f")
    assert (stats.new, stats.duplicates) == (0, 1)
    with pytest.raises(IngestConflictError):
        store.ingest("usage", "event_id", [usage("u-001 ", input_tokens=5)], "f")


def test_db_with_records_but_no_fingerprint_is_refused(tmp_path: Path) -> None:
    path = str(tmp_path / "s.duckdb")
    first = Store(path)
    first.ingest("usage", "event_id", [usage("u1")], "f")
    first.close()
    with pytest.raises(StaleStoreError, match="no input fingerprint"):
        Store(path).bind_inputs("aaa")


@pytest.mark.parametrize(
    "path",
    [
        "md:my_db",
        "MD:x",
        "motherduck:x",
        "s3://bucket/x.duckdb",
        "https://example.invalid/x",
        " md:x",
        "md:x ",
        "\tmd:x",
        "md :x",
        "motherduck :x",
        "  MotherDuck:x",
    ],
)
def test_hosted_db_targets_are_refused_without_connecting(
    path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from fdai_finops.errors import ValidationError

    def fail(*_a: object, **_k: object) -> None:
        raise AssertionError("duckdb.connect must not be called")

    monkeypatch.setattr(duckdb, "connect", fail)
    with pytest.raises(ValidationError):
        Store(path)


def test_commit_persists_and_rollback_leaves_no_open_transaction(tmp_path: Path) -> None:
    path = str(tmp_path / "s.duckdb")
    store = Store(path)
    with store.transaction():
        store.ingest("usage", "event_id", [usage("u1")], "f")
    store.close()
    store = Store(path)
    assert [r.source_id for r in store.records("usage")] == ["u1"]  # committed, visible on reopen
    with pytest.raises(RuntimeError), store.transaction():
        store.ingest("usage", "event_id", [usage("u2")], "f")
        raise RuntimeError("boom")
    assert [r.source_id for r in store.records("usage")] == ["u1"]
    with store.transaction():  # a fresh BEGIN works: nothing was left open
        store.ingest("usage", "event_id", [usage("u3")], "f")
    store.close()
    assert [r.source_id for r in Store(path).records("usage")] == ["u1", "u3"]


def test_rollback_also_on_keyboard_interrupt() -> None:
    store = Store()
    with pytest.raises(KeyboardInterrupt), store.transaction():
        store.ingest("usage", "event_id", [usage("u1")], "f")
        raise KeyboardInterrupt
    assert store.records("usage") == []
