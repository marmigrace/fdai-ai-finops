import json
from dataclasses import replace
from decimal import Decimal

import pytest

from conftest import export, make_store, outcome, usage
from fdai_finops.config import Config
from fdai_finops.engine import analyse, raise_for_status
from fdai_finops.errors import (
    CurrencyMismatchError,
    IngestConflictError,
    ReconciliationFailedError,
    ValidationError,
)
from fdai_finops.pricing import PriceCard
from fdai_finops.report import to_json


def test_allocation_sums_reconcile_to_export_total(cfg: Config, card: PriceCard) -> None:
    store = make_store(
        [
            usage("a", input_tokens=333_333),
            usage("b", input_tokens=333_333),
            usage("c", input_tokens=333_334, team_id="team-y"),
        ],
        exports=[export("x", "model-small", "0.50")],
    )
    r = analyse(store, cfg, card)
    allocated = sum(Decimal(a["amount"]) for a in r["allocations"])
    assert allocated == Decimal(r["totals"]["estimated_cost"]) == Decimal("0.50")
    assert r["status"] == "pass"


def test_unallocated_spend_is_reported_not_hidden(cfg: Config, card: PriceCard) -> None:
    store = make_store(
        [usage("a", team_id=None), usage("b")], exports=[export("x", "model-small", "1.00")]
    )
    r = analyse(store, cfg, card)
    assert r["totals"]["unallocated"] == "0.50"
    assert {
        "team": "UNALLOCATED",
        "application": "app-x",
        "model": "model-small",
        "amount": "0.50",
        "event_ids": ["a"],
    } in r["allocations"]


def test_duplicate_usage_does_not_inflate_totals(cfg: Config, card: PriceCard) -> None:
    store = make_store(
        [usage("a"), usage("a"), usage("a")], exports=[export("x", "model-small", "0.50")]
    )
    assert analyse(store, cfg, card)["totals"]["estimated_cost"] == "0.50"


def test_duplicate_export_line_not_double_counted(cfg: Config, card: PriceCard) -> None:
    store = make_store([usage("a")], exports=[export("x", "model-small", "0.50")] * 2)
    r = analyse(store, cfg, card)
    assert r["reconciliation"]["lines"][-1]["export"] == "0.50"


def test_conflicting_export_line_fails_loudly() -> None:
    with pytest.raises(IngestConflictError):
        make_store(exports=[export("x", "model-small", "0.50"), export("x", "model-small", "9.00")])


def test_late_arrival_counted_and_flagged(cfg: Config, card: PriceCard) -> None:
    late = usage("late", ingested_at="2026-12-05T00:00:00Z")
    r = analyse(
        make_store([usage("a"), late], exports=[export("x", "model-small", "1.00")]), cfg, card
    )
    assert r["late_arrivals"] == ["late"]
    assert r["totals"]["estimated_cost"] == "1.00"


def test_late_arrival_changes_result_on_rerun_and_stays_idempotent(
    cfg: Config, card: PriceCard
) -> None:
    store = make_store([usage("a")], exports=[export("x", "model-small", "1.00")])
    before = analyse(store, cfg, card)
    assert before["status"] == "fail"  # export has 1.00, usage only 0.50
    store.ingest("usage", "event_id", [usage("late", ingested_at="2026-12-05T00:00:00Z")], "t")
    after = analyse(store, cfg, card)
    assert after["status"] == "pass"
    store.ingest("usage", "event_id", [usage("late", ingested_at="2026-12-05T00:00:00Z")], "t")
    assert to_json(analyse(store, cfg, card)) == to_json(after)


def test_out_of_period_usage_excluded_but_reported(cfg: Config, card: PriceCard) -> None:
    store = make_store(
        [
            usage("a"),
            usage("old", event_time="2026-10-31T23:59:59Z"),
            usage("new", event_time="2026-12-01T00:00:00Z"),
        ],
        exports=[export("x", "model-small", "0.50")],
    )
    r = analyse(store, cfg, card)
    assert r["totals"]["estimated_cost"] == "0.50"
    assert [o["event_id"] for o in r["out_of_period"]] == ["new", "old"]


def test_unpriced_usage_fails_and_is_listed_not_guessed(cfg: Config, card: PriceCard) -> None:
    store = make_store(
        [usage("a"), usage("p", model="model-preview")],
        exports=[export("x", "model-small", "0.50")],
    )
    r = analyse(store, cfg, card)
    assert r["status"] == "fail"
    assert r["unpriced"] == [{"event_id": "p", "model": "model-preview", "date": "2026-11-10"}]
    assert r["totals"]["estimated_cost"] == "0.50"
    with pytest.raises(ReconciliationFailedError, match="no price"):
        raise_for_status(r)


def test_out_of_tolerance_fails_loudly(cfg: Config, card: PriceCard) -> None:
    store = make_store([usage("a")], exports=[export("x", "model-small", "0.56")])
    r = analyse(store, cfg, card)
    assert r["status"] == "fail"
    with pytest.raises(ReconciliationFailedError, match="exceeds tolerance"):
        raise_for_status(r)


def test_tolerance_boundary_is_inclusive(cfg: Config, card: PriceCard) -> None:
    at = analyse(make_store([usage("a")], exports=[export("x", "model-small", "0.55")]), cfg, card)
    over = analyse(
        make_store([usage("a")], exports=[export("x", "model-small", "0.56")]), cfg, card
    )
    under = analyse(
        make_store([usage("a")], exports=[export("x", "model-small", "0.45")]), cfg, card
    )
    assert (at["status"], over["status"], under["status"]) == ("pass", "fail", "pass")


def test_zero_tolerance_requires_exact_match(cfg: Config, card: PriceCard) -> None:
    strict = replace(cfg, abs_tolerance=Decimal(0))
    store = make_store([usage("a")], exports=[export("x", "model-small", "0.51")])
    assert analyse(store, strict, card)["status"] == "fail"


def test_export_model_with_no_usage_fails(cfg: Config, card: PriceCard) -> None:
    store = make_store(
        [usage("a")],
        exports=[export("x", "model-small", "0.50"), export("y", "model-ghost", "3.00")],
    )
    r = analyse(store, cfg, card)
    assert r["status"] == "fail"
    assert any("model-ghost" in x for x in r["failure_reasons"])


def test_mixed_currency_export_raises(cfg: Config, card: PriceCard) -> None:
    store = make_store([usage("a")], exports=[export("x", "model-small", "0.50", "EUR")])
    with pytest.raises(CurrencyMismatchError):
        analyse(store, cfg, card)


def test_export_for_other_period_raises(cfg: Config, card: PriceCard) -> None:
    store = make_store([usage("a")], exports=[export("x", "model-small", "0.50", period="2026-10")])
    with pytest.raises(ReconciliationFailedError, match="period"):
        analyse(store, cfg, card)


def test_nothing_to_reconcile_fails(cfg: Config, card: PriceCard) -> None:
    r = analyse(make_store(), cfg, card)
    assert r["status"] == "fail"
    assert r["failure_reasons"] == [
        "no usage in the period: nothing was reconciled",
        "no export lines: nothing was reconciled",
    ]
    assert r["totals"]["estimated_cost"] == "0.00"
    assert r["cost_per_outcome"]["cost_per_successful_task"] is None


def test_cost_per_outcome_zero_successes_is_none_not_a_crash(cfg: Config, card: PriceCard) -> None:
    store = make_store(
        [usage("a")], [outcome("o", "t-a", "failed")], [export("x", "model-small", "0.50")]
    )
    c = analyse(store, cfg, card)["cost_per_outcome"]
    assert c["cost_per_successful_task"] is None
    assert c["reason"] == "no_successful_outcomes"
    assert c["measured_cost"] == "0.50"  # the failed task's cost is still reported
    assert all(s["cost_per_successful_task"] is None for s in c["scenarios"])


def test_cost_per_outcome_failed_and_unknown_cost_stays_in_numerator(
    cfg: Config, card: PriceCard
) -> None:
    store = make_store(
        [usage("a"), usage("b"), usage("c")],
        [outcome("o1", "t-a"), outcome("o2", "t-b", "failed"), outcome("o3", "t-c", "unknown")],
        [export("x", "model-small", "1.50")],
    )
    c = analyse(store, cfg, card)["cost_per_outcome"]
    assert c["counts"] == {"success": 1, "failed": 1, "unknown": 1}
    assert c["cost_per_successful_task"] == "1.50"  # 1.50 total / 1 success


def test_outcome_without_usage_is_excluded_and_fails(cfg: Config, card: PriceCard) -> None:
    store = make_store([usage("a")], [outcome("o1", "t-a"), outcome("o2", "t-missing")])
    r = analyse(store, cfg, card)
    c = r["cost_per_outcome"]
    assert c["outcomes_without_usage"] == 1
    assert c["counts"]["success"] == 1  # the orphan is not in the denominator
    assert c["cost_per_successful_task"] == "0.50"
    assert r["status"] == "fail"
    assert any("no priced in-period usage" in x for x in r["failure_reasons"])


def test_two_outcomes_for_one_trace_are_refused_not_double_counted(
    cfg: Config, card: PriceCard
) -> None:
    store = make_store([usage("a")], [outcome("o1", "t-a"), outcome("o2", "t-a")])
    with pytest.raises(ValidationError, match="same trace_id"):
        analyse(store, cfg, card)


def test_pipe_in_names_does_not_collide(cfg: Config, card: PriceCard) -> None:
    store = make_store(
        [
            usage("a", team_id="a|b", application_id="c"),
            usage("b", team_id="a", application_id="b|c"),
        ],
        exports=[export("x", "model-small", "1.00")],
    )
    r = analyse(store, cfg, card)
    assert len(r["allocations"]) == 2
    assert [x["amount"] for x in r["allocations"]] == ["0.50", "0.50"]
    assert r["status"] == "pass"


def test_allocated_sum_mismatch_is_a_failure_reason(
    cfg: Config, card: PriceCard, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "fdai_finops.engine.allocate_cents", lambda parts: {k: Decimal("9.99") for k in parts}
    )
    r = analyse(make_store([usage("a")], exports=[export("x", "model-small", "0.50")]), cfg, card)
    assert r["status"] == "fail"
    assert "allocated sum differs from the estimated total" in r["failure_reasons"]


def test_assumptions_scale_in_sensitivity(cfg: Config, card: PriceCard) -> None:
    store = make_store([usage("a")], [outcome("o1", "t-a", human_review_minutes="30")])
    scenarios = analyse(store, cfg, card)["cost_per_outcome"]["scenarios"]
    totals = {s["assumption_multiplier"]: s["total"] for s in scenarios}
    # measured 0.50 + (30 min at 60.00/h = 30.00 + infra 5.00) * multiplier
    assert totals == {None: "0.50", "0.5": "18.00", "1": "35.50", "2": "70.50"}


def test_report_is_byte_identical_across_runs_and_ingest_order(
    cfg: Config, card: PriceCard
) -> None:
    events = [
        usage(f"e{i:02d}", input_tokens=100_000 + i * 7, team_id=f"team-{i % 3}") for i in range(30)
    ]
    one = analyse(make_store(events), cfg, card)
    two = analyse(make_store(list(reversed(events))), cfg, card)
    assert to_json(one) == to_json(two)
    json.loads(to_json(one))


def test_two_thousand_events_still_reconcile(cfg: Config, card: PriceCard) -> None:
    events = [
        usage(f"e{i:05d}", input_tokens=1_000 + i, output_tokens=3 * i, team_id=f"team-{i % 7}")
        for i in range(2000)
    ]
    r = analyse(make_store(events), cfg, card)
    assert sum(Decimal(a["amount"]) for a in r["allocations"]) == Decimal(
        r["totals"]["estimated_cost"]
    )
