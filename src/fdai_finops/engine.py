"""Cost, allocation, reconciliation and cost per outcome. Pure Decimal; no I/O.

Rounding happens once, at the reporting edge (see money.py). Estimates are usage-derived;
export values are billed. They stay separate and the difference is reported, never absorbed.
"""

from collections import defaultdict
from decimal import Decimal
from typing import Any

from . import CALCULATION_VERSION
from .config import Config
from .errors import CurrencyMismatchError, ReconciliationFailedError, ValidationError
from .models import (
    ExportLine,
    OutcomeRecord,
    UsageRecord,
    parse_export_line,
    parse_outcome,
    parse_usage,
)
from .money import allocate_cents, round_money
from .pricing import PriceCard, PriceEntry
from .store import RawRecord, Store

UNALLOCATED_TEAM = "UNALLOCATED"
ZERO = Decimal(0)


def _s(value: Decimal) -> str:
    return format(value, "f")


def _price_dict(entry: PriceEntry) -> dict[str, Any]:
    return {
        "ref": entry.ref,
        "model": entry.model,
        "input_per_million": _s(entry.input_per_million),
        "output_per_million": _s(entry.output_per_million),
        "cached_per_million": _s(entry.cached_per_million),
        "effective_from": entry.effective_from.isoformat(),
        "effective_to": entry.effective_to.isoformat() if entry.effective_to else None,
        "source": entry.source,
        "source_date": entry.source_date.isoformat(),
        "synthetic": entry.synthetic,
    }


def _usage(store: Store) -> list[tuple[RawRecord, UsageRecord]]:
    return [(r, parse_usage(r.data)) for r in store.records("usage")]


def check_unique_traces(outcomes: list[OutcomeRecord]) -> None:
    """Two outcomes for one trace would count its cost twice, so refuse them."""
    seen: set[str] = set()
    for o in outcomes:
        if o.trace_id in seen:
            raise ValidationError("more than one outcome for the same trace_id")
        seen.add(o.trace_id)


def validate_export_lines(lines: list[ExportLine], cfg: Config) -> None:
    """Wrong currency or period is an error, checked before anything is stored."""
    for line in lines:
        if line.currency != cfg.currency:
            raise CurrencyMismatchError(
                f"export line {line.line_id}: {line.currency} != configured {cfg.currency}"
            )
        if line.period != cfg.period:
            raise ReconciliationFailedError(
                f"export line {line.line_id}: period {line.period} != {cfg.period}"
            )


def _reconcile(
    estimate_by_model: dict[str, Decimal], lines: list[ExportLine], cfg: Config
) -> dict[str, Any]:
    validate_export_lines(lines, cfg)
    export_by_model: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for line in lines:
        export_by_model[line.model] += line.amount

    rows: list[dict[str, Any]] = []
    for model in sorted(set(estimate_by_model) | set(export_by_model)):
        rows.append(
            _recon_row(
                model, estimate_by_model.get(model, ZERO), export_by_model.get(model, ZERO), cfg
            )
        )
    rows.append(
        _recon_row(
            "TOTAL", sum(estimate_by_model.values(), ZERO), sum(export_by_model.values(), ZERO), cfg
        )
    )
    return {"tolerance": _s(cfg.abs_tolerance), "currency": cfg.currency, "lines": rows}


def _recon_row(name: str, estimate: Decimal, exported: Decimal, cfg: Config) -> dict[str, Any]:
    est, exp = round_money(estimate), round_money(exported)
    diff = exp - est
    return {
        "name": name,
        "estimate": _s(est),
        "export": _s(exp),
        "difference": _s(diff),
        "within_tolerance": abs(diff) <= cfg.abs_tolerance,
    }


def _outcomes(
    outcomes: list[OutcomeRecord], cost_by_trace: dict[str, Decimal], cfg: Config
) -> dict[str, Any]:
    counts = {"success": 0, "failed": 0, "unknown": 0}
    minutes = ZERO
    without_usage = 0
    linked_traces: set[str] = set()
    for o in outcomes:
        if o.trace_id not in cost_by_trace:
            without_usage += 1  # no priced in-period usage: excluded from every figure below
            continue
        linked_traces.add(o.trace_id)
        counts[o.status] += 1
        minutes += o.human_review_minutes
    # One outcome per trace is enforced in analyse, so each trace cost is counted exactly once.
    measured = sum((cost_by_trace[t] for t in linked_traces), ZERO)
    # Cost of failed and unknown tasks stays in the numerator: successes carry the cost of waste.
    successes = counts["success"]
    review = minutes / Decimal(60) * cfg.human_review_rate_per_hour

    def per_success(total: Decimal) -> str | None:
        return _s(round_money(total / successes)) if successes else None

    scenarios = [
        {
            "name": "measured_only",
            "assumption_multiplier": None,
            "total": _s(round_money(measured)),
            "cost_per_successful_task": per_success(measured),
        }
    ]
    for m in cfg.sensitivity_multipliers:
        total = measured + (review + cfg.infra_cost_per_period) * m
        scenarios.append(
            {
                "name": "measured_plus_assumed",
                "assumption_multiplier": _s(m),
                "total": _s(round_money(total)),
                "cost_per_successful_task": per_success(total),
            }
        )
    return {
        "denominator": "successful outcomes (status == success) in the period",
        "numerator": "priced usage cost of every trace that has an outcome, incl. failed/unknown",
        "counts": counts,
        "outcomes_without_usage": without_usage,  # excluded; makes the status fail
        "measured_cost": _s(round_money(measured)),
        "cost_per_successful_task": per_success(measured),
        "reason": None if successes else "no_successful_outcomes",
        "assumptions": {
            "label": "SYNTHETIC assumptions, not measured",
            "human_review_minutes": _s(minutes),
            "human_review_rate_per_hour": _s(cfg.human_review_rate_per_hour),
            "human_review_cost": _s(round_money(review)),
            "infra_cost_per_period": _s(cfg.infra_cost_per_period),
        },
        "scenarios": scenarios,
    }


def analyse(store: Store, cfg: Config, card: PriceCard) -> dict[str, Any]:
    """Build the full report (a JSON-ready dict). Does not raise on out-of-tolerance: see status."""
    in_period: list[dict[str, Any]] = []
    out_of_period: list[dict[str, Any]] = []
    unpriced: list[dict[str, Any]] = []
    late: list[str] = []
    groups: dict[tuple[str, str, str], Decimal] = defaultdict(lambda: ZERO)
    group_events: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    by_model: dict[str, Decimal] = defaultdict(lambda: ZERO)
    cost_by_trace: dict[str, Decimal] = defaultdict(lambda: ZERO)
    prices_used: dict[str, PriceEntry] = {}

    for raw, rec in _usage(store):
        priced = card.cost(rec)
        day = rec.event_time.date()
        if not (cfg.start <= day < cfg.end):
            out_of_period.append(
                {
                    "event_id": rec.event_id,
                    "event_time": rec.event_time.isoformat(),
                    "cost": _s(round_money(priced[0])) if priced else None,
                    "note": "outside the period: excluded from totals, reported here",
                }
            )
            continue
        if priced is None:
            unpriced.append({"event_id": rec.event_id, "model": rec.model, "date": day.isoformat()})
            continue
        amount, entry = priced
        prices_used[entry.ref] = entry
        is_late = rec.ingested_at > cfg.late_cutoff_utc
        if is_late:
            late.append(rec.event_id)
        key = (rec.team_id or UNALLOCATED_TEAM, rec.application_id, rec.model)
        groups[key] += amount
        group_events[key].append(rec.event_id)
        by_model[rec.model] += amount
        cost_by_trace[rec.trace_id] += amount
        in_period.append(
            {
                "event_id": rec.event_id,
                "trace_id": rec.trace_id,
                "evaluation_run_id": rec.evaluation_run_id,
                "content_hash": raw.content_hash,
                "source_file": raw.source_file,
                "price_ref": entry.ref,
                "cost_unrounded": _s(amount),
                "late": is_late,
            }
        )

    rounded = allocate_cents(groups)
    allocations = []
    for key in sorted(groups):
        team, app, model = key
        allocations.append(
            {
                "team": team,
                "application": app,
                "model": model,
                "amount": _s(rounded[key]),
                "event_ids": sorted(group_events[key]),
            }
        )
    total_unrounded = sum(groups.values(), ZERO)
    unallocated = sum((v for k, v in groups.items() if k[0] == UNALLOCATED_TEAM), ZERO)

    lines = [parse_export_line(r.data) for r in store.records("export")]
    reconciliation = _reconcile(dict(by_model), lines, cfg)
    reasons: list[str] = []
    if not by_model and not unpriced:
        reasons.append("no usage in the period: nothing was reconciled")
    if not lines:
        reasons.append("no export lines: nothing was reconciled")
    for row in reconciliation["lines"]:
        if not row["within_tolerance"]:
            reasons.append(f"{row['name']}: difference {row['difference']} exceeds tolerance")
    if unpriced:
        reasons.append(f"{len(unpriced)} usage record(s) have no price: estimate is incomplete")

    outcomes = [parse_outcome(r.data) for r in store.records("outcome")]
    check_unique_traces(outcomes)
    cost_outcome = _outcomes(outcomes, cost_by_trace, cfg)
    if cost_outcome["outcomes_without_usage"]:
        reasons.append(
            f"{cost_outcome['outcomes_without_usage']} outcome(s) have no priced in-period usage"
        )
    if sum(rounded.values(), ZERO) != round_money(total_unrounded):
        reasons.append("allocated sum differs from the estimated total")
    return {
        "calculation_version": CALCULATION_VERSION,
        "synthetic": True,
        "period": cfg.period,
        "currency": cfg.currency,
        "rounding": "2 decimal places, round half to even, applied once at reporting; "
        "allocation lines use largest-remainder so they sum to the rounded total",
        "status": "fail" if reasons else "pass",
        "failure_reasons": reasons,
        "totals": {
            "estimated_cost": _s(round_money(total_unrounded)),
            "allocated_sum": _s(sum(rounded.values(), ZERO)),
            "unallocated": _s(round_money(unallocated)),
            "unpriced_events": len(unpriced),
        },
        "allocations": allocations,
        "unpriced": unpriced,
        "late_arrivals": sorted(late),
        "out_of_period": out_of_period,
        "reconciliation": reconciliation,
        "cost_per_outcome": cost_outcome,
        "provenance": {
            "prices_used": [_price_dict(prices_used[k]) for k in sorted(prices_used)],
            "late_cutoff": cfg.late_cutoff_utc.isoformat(),
            "events": sorted(in_period, key=lambda e: e["event_id"]),
        },
    }


def raise_for_status(report: dict[str, Any]) -> None:
    """Fail loudly: out-of-tolerance or incomplete reconciliation is an exception, not a note."""
    if report["status"] != "pass":
        raise ReconciliationFailedError("; ".join(report["failure_reasons"]))
