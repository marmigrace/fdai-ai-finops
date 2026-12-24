"""Command line: load fixtures into DuckDB, build the report, write JSON and Markdown."""

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from .config import parse_config
from .engine import analyse
from .errors import FinopsError
from .pricing import PriceCard
from .report import to_json, to_markdown
from .store import Store


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _read_csv(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_report(fixtures: Path, db_path: str = ":memory:") -> dict[str, Any]:
    cfg = parse_config(json.loads((fixtures / "config.json").read_text(encoding="utf-8")))
    price_raw = json.loads((fixtures / "price_card.json").read_text(encoding="utf-8"))
    card = PriceCard.from_dict(price_raw, cfg.currency)
    store = Store(db_path)
    try:
        sources = {
            "usage": ("usage_events.jsonl", "event_id", _read_jsonl),
            "outcome": ("outcomes.jsonl", "outcome_id", _read_jsonl),
            "export": ("billing_export.csv", "line_id", _read_csv),
        }
        inputs = []
        for kind, (name, id_field, reader) in sources.items():
            path = fixtures / name
            stats = store.ingest(kind, id_field, reader(path), name)
            inputs.append(
                {
                    "kind": kind,
                    "file": name,
                    "sha256": _sha(path),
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
    parser.add_argument("--db", default=":memory:", help="DuckDB file (default: in memory)")
    args = parser.parse_args(argv)
    try:
        report = build_report(args.fixtures, args.db)
    except FinopsError as exc:
        print(f"FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "report.json").write_text(to_json(report), encoding="utf-8")
    (args.out / "report.md").write_text(to_markdown(report), encoding="utf-8")
    print(f"reconciliation: {report['status']}; wrote {args.out}/report.json and report.md")
    for reason in report["failure_reasons"]:
        print(f"  - {reason}", file=sys.stderr)
    return 0 if report["status"] == "pass" else 1
