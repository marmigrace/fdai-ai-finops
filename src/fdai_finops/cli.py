"""Command line: load fixtures into DuckDB, build the report, write JSON and Markdown."""

import argparse
import csv
import hashlib
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .config import parse_config
from .engine import analyse, check_unique_traces, validate_export_lines
from .errors import FinopsError, ValidationError
from .models import parse_export_line, parse_outcome, parse_usage
from .pricing import PriceCard
from .report import to_json, to_markdown
from .store import Store


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValidationError(f"{path.name} line {number}: not valid JSON") from exc
        if not isinstance(row, dict):
            raise ValidationError(f"{path.name} line {number}: expected a JSON object")
        rows.append(row)
    return rows


def _read_csv(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for number, row in enumerate(rows, 2):
        if None in row or None in row.values():
            raise ValidationError(f"{path.name} line {number}: wrong number of columns")
    return [dict(r) for r in rows]


def _read_json_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValidationError(f"{path.name}: not valid JSON") from exc
    if not isinstance(value, dict):
        raise ValidationError(f"{path.name}: expected a JSON object")
    return value


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_report(fixtures: Path, db_path: str = ":memory:") -> dict[str, Any]:
    """Read and validate every input first, then store them all in one transaction.

    A bad record anywhere means nothing is stored. A DuckDB file is pinned to one set of
    inputs (fingerprint); it is scratch space, not a place to accumulate runs.
    """
    cfg = parse_config(_read_json_object(fixtures / "config.json"))
    card = PriceCard.from_dict(_read_json_object(fixtures / "price_card.json"), cfg.currency)
    sources: dict[str, tuple[str, str, Callable[[Path], list[dict[str, Any]]]]] = {
        "usage": ("usage_events.jsonl", "event_id", _read_jsonl),
        "outcome": ("outcomes.jsonl", "outcome_id", _read_jsonl),
        "export": ("billing_export.csv", "line_id", _read_csv),
    }
    rows = {kind: reader(fixtures / name) for kind, (name, _, reader) in sources.items()}
    for row in rows["usage"]:
        parse_usage(row)
    repeats_removed = {json.dumps(r, sort_keys=True): r for r in rows["outcome"]}.values()
    check_unique_traces([parse_outcome(row) for row in repeats_removed])
    validate_export_lines([parse_export_line(row) for row in rows["export"]], cfg)

    names = [sources[k][0] for k in sources] + ["price_card.json", "config.json"]
    fingerprint = hashlib.sha256(
        "".join(_sha(fixtures / n) for n in names).encode("ascii")
    ).hexdigest()
    store = Store(db_path)
    try:
        inputs = []
        with store.transaction():
            store.bind_inputs(fingerprint)
            for kind, (name, id_field, _) in sources.items():
                stats = store.ingest(kind, id_field, rows[kind], name)
                inputs.append(
                    {
                        "kind": kind,
                        "file": name,
                        "sha256": _sha(fixtures / name),
                        "new": stats.new,
                        "duplicates_ignored": stats.duplicates,
                    }
                )
        report = analyse(store, cfg, card)
    finally:
        store.close()
    report["provenance"]["inputs"] = inputs
    report["provenance"]["price_card_sha256"] = _sha(fixtures / "price_card.json")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="fdai_finops", description=__doc__)
    parser.add_argument("--fixtures", type=Path, default=Path("fixtures"))
    parser.add_argument("--out", type=Path, default=Path("examples/reports"))
    parser.add_argument(
        "--db",
        default=":memory:",
        help="DuckDB file, scratch only: refused if it was filled from different inputs "
        "(default: in memory)",
    )
    args = parser.parse_args(argv)
    try:
        report = build_report(args.fixtures, args.db)
    except (
        FinopsError,
        OSError,
        ValueError,
        csv.Error,
        TypeError,
        AttributeError,
        KeyError,
    ) as exc:
        # Never a traceback. Messages name the file and position, not the record contents.
        print(f"FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "report.json").write_text(to_json(report), encoding="utf-8")
    (args.out / "report.md").write_text(to_markdown(report), encoding="utf-8")
    print(f"reconciliation: {report['status']}; wrote {args.out}/report.json and report.md")
    for reason in report["failure_reasons"]:
        print(f"  - {reason}", file=sys.stderr)
    return 0 if report["status"] == "pass" else 1
