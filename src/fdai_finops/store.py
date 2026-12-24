"""DuckDB store for raw, immutable source records.

Insert only. Same source ID and same content hash = duplicate, ignored (reruns are idempotent).
Same source ID with different content = conflict, raised. Nothing is updated or deleted.
"""

import hashlib
import json
from dataclasses import dataclass
from typing import Any

import duckdb

from .errors import IngestConflictError

KINDS = ("usage", "outcome", "export", "price")


def content_hash(record: dict[str, Any]) -> str:
    canonical = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class IngestStats:
    new: int
    duplicates: int


@dataclass(frozen=True)
class RawRecord:
    source_id: str
    content_hash: str
    source_file: str
    data: dict[str, Any]


class Store:
    def __init__(self, path: str = ":memory:") -> None:
        self._db = duckdb.connect(path)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS raw_records ("
            "kind VARCHAR NOT NULL, source_id VARCHAR NOT NULL, content_hash VARCHAR NOT NULL, "
            "source_file VARCHAR NOT NULL, payload VARCHAR NOT NULL, "
            "PRIMARY KEY (kind, source_id))"
        )

    def close(self) -> None:
        self._db.close()

    def ingest(
        self, kind: str, id_field: str, records: list[dict[str, Any]], source_file: str
    ) -> IngestStats:
        if kind not in KINDS:
            raise ValueError(f"unknown kind {kind!r}")
        new = duplicates = 0
        for record in records:
            source_id = str(record.get(id_field, "")).strip()
            if not source_id:
                raise IngestConflictError(f"{kind}: record without {id_field}: {record!r}")
            digest = content_hash(record)
            row = self._db.execute(
                "SELECT content_hash FROM raw_records WHERE kind = ? AND source_id = ?",
                [kind, source_id],
            ).fetchone()
            if row is None:
                self._db.execute(
                    "INSERT INTO raw_records VALUES (?, ?, ?, ?, ?)",
                    [kind, source_id, digest, source_file, json.dumps(record, sort_keys=True)],
                )
                new += 1
            elif row[0] == digest:
                duplicates += 1
            else:
                raise IngestConflictError(
                    f"{kind} {source_id}: seen before with different content "
                    f"(stored {row[0][:12]}, new {digest[:12]})"
                )
        return IngestStats(new, duplicates)

    def records(self, kind: str) -> list[RawRecord]:
        rows = self._db.execute(
            "SELECT source_id, content_hash, source_file, payload FROM raw_records "
            "WHERE kind = ? ORDER BY source_id",
            [kind],
        ).fetchall()
        return [RawRecord(r[0], r[1], r[2], json.loads(r[3])) for r in rows]
