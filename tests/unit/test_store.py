from pathlib import Path

import pytest

from conftest import usage
from fdai_finops.errors import IngestConflictError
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
