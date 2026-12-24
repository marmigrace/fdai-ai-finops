"""End to end on the committed synthetic fixtures. Expected numbers are written out by hand
(see docs/architecture/usage-reconciliation.md for the arithmetic), not read back from the code."""

import json
import shutil
from pathlib import Path

import pytest

from conftest import FIXTURES
from fdai_finops.cli import build_report, main
from fdai_finops.report import to_json, to_markdown

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "reports"


def test_golden_totals_and_allocation() -> None:
    r = build_report(FIXTURES)
    assert r["status"] == "pass"
    # 1.75 + 1.00 + 2.50 + 4.00 + 5.333328 + 3.00 + 0.50 + 2.00 (late u-010) = 20.083328
    assert r["totals"] == {
        "estimated_cost": "20.08",
        "allocated_sum": "20.08",
        "unallocated": "0.50",
        "unpriced_events": 0,
    }
    got = {(a["team"], a["application"], a["model"]): a["amount"] for a in r["allocations"]}
    assert got == {
        ("team-alpha", "app-search", "model-small"): "4.75",
        ("team-alpha", "app-search", "model-large"): "2.50",
        ("team-beta", "app-support", "model-large"): "9.33",
        ("team-beta", "app-support", "model-small"): "3.00",
        ("UNALLOCATED", "app-batch", "model-small"): "0.50",
    }


def test_golden_reconciliation_difference_is_visible() -> None:
    lines = {x["name"]: x for x in build_report(FIXTURES)["reconciliation"]["lines"]}
    assert (lines["model-small"]["estimate"], lines["model-small"]["export"]) == ("8.25", "8.25")
    assert lines["model-large"]["estimate"] == "11.83"
    assert lines["model-large"]["export"] == "11.84"  # duplicate export line not added twice
    assert lines["TOTAL"]["difference"] == "0.01"


def test_golden_exceptions_and_ingest_counts() -> None:
    r = build_report(FIXTURES)
    assert r["late_arrivals"] == ["u-010"]
    assert [o["event_id"] for o in r["out_of_period"]] == ["u-011"]
    inputs = {i["kind"]: i for i in r["provenance"]["inputs"]}
    assert (inputs["usage"]["new"], inputs["usage"]["duplicates_ignored"]) == (9, 1)
    assert (inputs["export"]["new"], inputs["export"]["duplicates_ignored"]) == (2, 1)


def test_golden_cost_per_outcome() -> None:
    c = build_report(FIXTURES)["cost_per_outcome"]
    assert c["counts"] == {"success": 6, "failed": 1, "unknown": 1}
    assert c["measured_cost"] == "20.08"
    assert c["cost_per_successful_task"] == "3.35"  # 20.083328 / 6
    assert c["assumptions"]["human_review_cost"] == "40.00"  # 40 min at 60.00/h
    totals = {s["assumption_multiplier"]: s["total"] for s in c["scenarios"]}
    assert totals == {None: "20.08", "0.5": "42.58", "1": "65.08", "2": "110.08"}


def test_every_event_traces_to_a_source_hash_and_a_dated_price() -> None:
    r = build_report(FIXTURES)
    refs = {p["ref"] for p in r["provenance"]["prices_used"]}
    assert all(
        p["synthetic"] and p["source"] and p["source_date"] for p in r["provenance"]["prices_used"]
    )
    for event in r["provenance"]["events"]:
        assert len(event["content_hash"]) == 64 and event["price_ref"] in refs
    by_id = {e["event_id"]: e["price_ref"] for e in r["provenance"]["events"]}
    assert by_id["u-003"] == "model-large@2026-01-01"  # 10 Nov: old price
    assert by_id["u-004"] == "model-large@2026-11-16"  # 20 Nov: new price


def test_committed_example_report_matches_a_fresh_run() -> None:
    r = build_report(FIXTURES)
    assert (EXAMPLES / "report.json").read_text() == to_json(r)
    assert (EXAMPLES / "report.md").read_text() == to_markdown(r)


def test_two_runs_are_identical() -> None:
    assert to_json(build_report(FIXTURES)) == to_json(build_report(FIXTURES))


def test_cli_exit_codes(tmp_path: Path) -> None:
    out = tmp_path / "out"
    assert main(["--fixtures", str(FIXTURES), "--out", str(out)]) == 0
    assert json.loads((out / "report.json").read_text())["status"] == "pass"

    bad = tmp_path / "bad"
    shutil.copytree(FIXTURES, bad)
    (bad / "billing_export.csv").write_text(
        "line_id,period,model,amount,currency\nx-1,2026-11,model-small,9.00,USD\n"
    )
    assert main(["--fixtures", str(bad), "--out", str(tmp_path / "o2")]) == 1  # out of tolerance

    (bad / "billing_export.csv").write_text(
        "line_id,period,model,amount,currency\nx-1,2026-11,model-small,8.25,EUR\n"
    )
    assert main(["--fixtures", str(bad), "--out", str(tmp_path / "o3")]) == 2  # mixed currency


def test_cli_failure_prints_reason_and_still_writes_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = tmp_path / "bad"
    shutil.copytree(FIXTURES, bad)
    (bad / "billing_export.csv").write_text(
        "line_id,period,model,amount,currency\nx-1,2026-11,model-small,9.00,USD\n"
    )
    assert main(["--fixtures", str(bad), "--out", str(tmp_path / "o")]) == 1
    assert "exceeds tolerance" in capsys.readouterr().err
    assert json.loads((tmp_path / "o" / "report.json").read_text())["status"] == "fail"


def test_rerun_against_same_duckdb_file_is_idempotent(tmp_path: Path) -> None:
    db = str(tmp_path / "finops.duckdb")
    first = build_report(FIXTURES, db)
    second = build_report(FIXTURES, db)
    assert second["totals"] == first["totals"]
    assert all(i["new"] == 0 for i in second["provenance"]["inputs"])
