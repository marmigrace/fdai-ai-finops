"""DuckDB store for raw, immutable source records.

Insert only. Same source ID and same content hash = duplicate, ignored (reruns are idempotent).
Same source ID with different content = conflict, raised. Nothing is updated or deleted.
"""

import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

import duckdb

from .errors import IngestConflictError, StaleStoreError, ValidationError

KINDS = ("usage", "outcome", "export")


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
        compact = "".join(path.lower().split())  # "md :x" and "\tmd:x" must not slip through
        if path != path.strip() or "://" in compact or compact.startswith(("md:", "motherduck:")):
            raise ValidationError("db: only a local file or :memory: is allowed")
        self._db = duckdb.connect(path)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS raw_records ("
            "kind VARCHAR NOT NULL, source_id VARCHAR NOT NULL, content_hash VARCHAR NOT NULL, "
            "source_file VARCHAR NOT NULL, payload VARCHAR NOT NULL, "
            "PRIMARY KEY (kind, source_id))"
        )
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS run_meta (key VARCHAR PRIMARY KEY, value VARCHAR NOT NULL)"
        )

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """All-or-nothing: any error inside rolls back every insert made inside."""
        self._db.execute("BEGIN TRANSACTION")
        try:
            yield
        except BaseException:
            self._db.execute("ROLLBACK")
            raise
        self._db.execute("COMMIT")

    def bind_inputs(self, fingerprint: str) -> None:
        """Pin this file to one set of inputs. A later run with other inputs is refused."""
        row = self._db.execute("SELECT value FROM run_meta WHERE key = 'fingerprint'").fetchone()
        if row is None:
            stored = self._db.execute("SELECT count(*) FROM raw_records").fetchone()
            if stored is not None and stored[0]:
                raise StaleStoreError("this DuckDB file has records but no input fingerprint")
            self._db.execute("INSERT INTO run_meta VALUES ('fingerprint', ?)", [fingerprint])
        elif row[0] != fingerprint:
            raise StaleStoreError(
                "this DuckDB file was filled from different inputs or config; use a new file"
            )

    def close(self) -> None:
        self._db.close()

    def ingest(
        self, kind: str, id_field: str, records: list[dict[str, Any]], source_file: str
    ) -> IngestStats:
        if kind not in KINDS:
            raise ValueError(f"unknown kind {kind!r}")
        new = duplicates = 0
        for index, raw_record in enumerate(records):
            # Normalise before hashing so "u-001 " and "u-001" are the same record.
            record = {k: v.strip() if isinstance(v, str) else v for k, v in raw_record.items()}
            where = f"{kind} {source_file}[{index}]"  # never print record contents
            source_id = str(record.get(id_field, "")).strip()
            if not source_id:
                raise IngestConflictError(f"{where}: missing {id_field}")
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
                    f"{where}: ID seen before with different content "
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
