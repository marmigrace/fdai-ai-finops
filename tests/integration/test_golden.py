"""End to end on the committed synthetic fixtures. Expected numbers are written out by hand
(see docs/architecture/usage-reconciliation.md for the arithmetic), not read back from the code."""

import json
import shutil
from pathlib import Path

import duckdb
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


def _copy(tmp_path: Path) -> Path:
    bad = tmp_path / "fx"
    shutil.copytree(FIXTURES, bad)
    return bad


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("usage_events.jsonl", "{not json\n"),
        ("usage_events.jsonl", "[1, 2]\n"),
        ("usage_events.jsonl", "\xff\xfe\n"),
        ("outcomes.jsonl", '{"outcome_id": "o", "trace_id": "t", "status": "maybe"}\n'),
        ("billing_export.csv", "line_id,period,model,amount,currency\nx,2026-11,m,1e3,USD\n"),
        ("billing_export.csv", "line_id,period,model,amount,currency\nx,2026-11,m\n"),
        ("billing_export.csv", "line_id,period,model,amount,currency\nx,2026-11,m,1,USD,extra\n"),
        ("config.json", "[]"),
        ("config.json", "{"),
        ("price_card.json", '{"currency": "USD", "entries": [1]}'),
    ],
)
def test_malformed_input_prints_failed_and_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str, content: str
) -> None:
    bad = _copy(tmp_path)
    (bad / name).write_bytes(content.encode("latin-1"))
    assert main(["--fixtures", str(bad), "--out", str(tmp_path / "o")]) == 2
    err = capsys.readouterr().err
    assert err.startswith("FAILED:") and "Traceback" not in err


def test_missing_file_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = _copy(tmp_path)
    (bad / "outcomes.jsonl").unlink()
    assert main(["--fixtures", str(bad), "--out", str(tmp_path / "o")]) == 2
    assert "FAILED:" in capsys.readouterr().err


def test_duplicate_trace_outcomes_exit_2_and_store_nothing(tmp_path: Path) -> None:
    bad = _copy(tmp_path)
    with (bad / "outcomes.jsonl").open("a") as f:
        f.write('{"outcome_id":"o-dup","trace_id":"t-001","status":"success"}\n')
    db = tmp_path / "s.duckdb"
    assert main(["--fixtures", str(bad), "--out", str(tmp_path / "o"), "--db", str(db)]) == 2
    assert not (tmp_path / "o").exists() or not list((tmp_path / "o").iterdir())


def test_bad_export_currency_stores_nothing(tmp_path: Path) -> None:
    from fdai_finops.store import Store

    bad = _copy(tmp_path)
    (bad / "billing_export.csv").write_text(
        "line_id,period,model,amount,currency\nx,2026-11,model-small,8.25,EUR\n"
    )
    db = str(tmp_path / "s.duckdb")
    assert main(["--fixtures", str(bad), "--out", str(tmp_path / "o"), "--db", db]) == 2
    store = Store(db)
    assert store.records("usage") == [] and store.records("export") == []


def test_stale_db_with_different_inputs_is_refused(tmp_path: Path) -> None:
    db = str(tmp_path / "s.duckdb")
    assert main(["--fixtures", str(FIXTURES), "--out", str(tmp_path / "a"), "--db", db]) == 0
    other = _copy(tmp_path)
    with (other / "usage_events.jsonl").open("a") as f:
        f.write(
            '{"event_id":"u-999","trace_id":"t-999","application_id":"a","model":"model-small",'
            '"deployment":"d","input_tokens":1,"output_tokens":1,'
            '"event_time":"2026-11-02T00:00:00Z","ingested_at":"2026-11-02T00:00:00Z"}\n'
        )
    assert main(["--fixtures", str(other), "--out", str(tmp_path / "b"), "--db", db]) == 2
    assert main(["--fixtures", str(FIXTURES), "--out", str(tmp_path / "c"), "--db", db]) == 0


def test_db_that_is_a_directory_or_not_duckdb_or_has_no_parent_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    not_db = tmp_path / "junk.duckdb"
    not_db.write_text("this is not a duckdb file" * 50)
    for target in (str(tmp_path), str(not_db), str(tmp_path / "missing" / "x.duckdb")):
        assert (
            main(["--fixtures", str(FIXTURES), "--out", str(tmp_path / "o"), "--db", target]) == 2
        )
        err = capsys.readouterr().err
        assert err.startswith("FAILED:") and "Traceback" not in err


@pytest.mark.parametrize("target", ["md:db", " MD:db", "motherduck:db", "s3://b/x.duckdb"])
def test_hosted_db_targets_exit_2_without_connecting(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    target: str,
) -> None:
    def fail(*_a: object, **_k: object) -> None:
        raise AssertionError("duckdb.connect must not be called")

    monkeypatch.setattr(duckdb, "connect", fail)
    assert main(["--fixtures", str(FIXTURES), "--out", str(tmp_path / "o"), "--db", target]) == 2
    assert "FAILED:" in capsys.readouterr().err


def test_out_path_that_is_a_file_or_unwritable_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    a_file = tmp_path / "file"
    a_file.write_text("x")
    assert main(["--fixtures", str(FIXTURES), "--out", str(a_file)]) == 2
    assert "FAILED:" in capsys.readouterr().err
    under_file = a_file / "sub"
    assert main(["--fixtures", str(FIXTURES), "--out", str(under_file)]) == 2
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    (blocked / "report.json").mkdir()  # cannot write a file where a directory exists
    assert main(["--fixtures", str(FIXTURES), "--out", str(blocked)]) == 2
    assert "Traceback" not in capsys.readouterr().err


@pytest.mark.parametrize(
    ("name", "content"),
    [
        (
            "config.json",
            '{"period":"2026-11","currency":"USD","abs_tolerance":"0.05",'
            '"late_cutoff":"2026-12-01T00:00:00Z",'
            '"assumptions":{"sensitivity_multipliers":"1"}}',
        ),
        (
            "config.json",
            '{"period":"2026-11","currency":"USD","abs_tolerance":"0.05",'
            '"late_cutoff":"2026-12-01T00:00:00Z","assumptions":[]}',
        ),
        ("price_card.json", '{"currency":"USD","entries":{"a":1}}'),
        ("price_card.json", '{"currency":"USD","entries":[[]]}'),
        ("billing_export.csv", "line_id,period,model,amount,currency\nx,2026-11,TOTAL,1,USD\n"),
        ("billing_export.csv", "line_id,period\nx,2026-11\n"),
        ("outcomes.jsonl", '{"outcome_id":"o","trace_id":"t","status":["success"]}\n'),
        ("usage_events.jsonl", '{"event_id":["a"]}\n'),
    ],
)
def test_structurally_wrong_input_is_a_validation_error_not_a_crash(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str, content: str
) -> None:
    bad = _copy(tmp_path)
    (bad / name).write_text(content)
    assert main(["--fixtures", str(bad), "--out", str(tmp_path / "o")]) == 2
    err = capsys.readouterr().err
    assert "ValidationError" in err or "CurrencyMismatchError" in err or "FAILED:" in err
    assert "Traceback" not in err


def test_event_time_overflow_and_deep_nesting_exit_2_cleanly(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for name, line in (
        ("usage_events.jsonl", None),
        ("config.json", "[" * 100000),
    ):
        fx = tmp_path / name.split(".")[0]
        shutil.copytree(FIXTURES, fx)
        if line is None:
            first, *rest = (fx / name).read_text().splitlines()
            row = json.loads(first)
            row["event_time"] = "0001-01-01T00:00:00+23:59"
            (fx / name).write_text("\n".join([json.dumps(row), *rest]) + "\n")
        else:
            (fx / name).write_text(line)
        assert main(["--fixtures", str(fx), "--out", str(tmp_path / "o")]) == 2
        err = capsys.readouterr().err
        assert err.startswith("FAILED:") and "Traceback" not in err
    jl = tmp_path / "jl"
    shutil.copytree(FIXTURES, jl)
    (jl / "outcomes.jsonl").write_text("[" * 100000 + "\n")
    assert main(["--fixtures", str(jl), "--out", str(tmp_path / "o")]) == 2
    assert capsys.readouterr().err.startswith("FAILED:")
