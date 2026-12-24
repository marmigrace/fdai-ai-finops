"""Render the report dict as stable JSON and human-readable Markdown."""

import json
from typing import Any


def to_json(report: dict[str, Any]) -> str:
    return json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def _ids(rows: list[dict[str, Any]]) -> str:
    return ", ".join(x["event_id"] for x in rows) or "none"


def to_markdown(r: dict[str, Any]) -> str:
    t, c = r["totals"], r["cost_per_outcome"]
    out = [
        f"# AI usage cost report, {r['period']} ({r['currency']})",
        "",
        "SYNTHETIC data and prices. Not an invoice, not a real account.",
        "",
        f"Reconciliation status: **{r['status'].upper()}**",
    ]
    out += [f"- {reason}" for reason in r["failure_reasons"]]
    out += [
        "",
        "## Totals (estimated from usage, price card applied)",
        f"- Estimated cost: {t['estimated_cost']}",
        f"- Allocated sum: {t['allocated_sum']}",
        f"- Unallocated (no team): {t['unallocated']}",
        f"- Usage records with no price: {t['unpriced_events']}",
        f"- Rounding: {r['rounding']}",
        "",
        "## Allocation",
        "| Team | Application | Model | Amount |",
        "|---|---|---|---|",
    ]
    out += [
        f"| {a['team']} | {a['application']} | {a['model']} | {a['amount']} |"
        for a in r["allocations"]
    ]
    rec = r["reconciliation"]
    out += [
        "",
        f"## Reconciliation against the export (tolerance {rec['tolerance']} per line)",
        "| Line | Estimate | Export | Difference | Within tolerance |",
        "|---|---|---|---|---|",
    ]
    out += [
        f"| {x['name']} | {x['estimate']} | {x['export']} | {x['difference']} "
        f"| {'yes' if x['within_tolerance'] else 'NO'} |"
        for x in rec["lines"]
    ]
    out += [
        "",
        "## Exceptions (reported, not hidden)",
        f"- Late arrivals (counted): {', '.join(r['late_arrivals']) or 'none'}",
        f"- Out of period (excluded): {_ids(r['out_of_period'])}",
        f"- Unpriced: {_ids(r['unpriced'])}",
        "",
        "## Cost per successful task",
        f"- Denominator: {c['denominator']}",
        f"- Numerator: {c['numerator']}",
        f"- Outcomes: {c['counts']}",
        f"- Measured cost: {c['measured_cost']}",
        f"- Cost per successful task (measured only): {c['cost_per_successful_task'] or 'n/a'}"
        + (f" ({c['reason']})" if c["reason"] else ""),
        f"- {c['assumptions']['label']}: human review cost "
        f"{c['assumptions']['human_review_cost']}, "
        f"infra {c['assumptions']['infra_cost_per_period']}",
        "",
        "| Scenario | Assumption multiplier | Total | Per successful task |",
        "|---|---|---|---|",
    ]
    out += [
        f"| {s['name']} | {s['assumption_multiplier'] or '-'} | {s['total']} "
        f"| {s['cost_per_successful_task'] or 'n/a'} |"
        for s in c["scenarios"]
    ]
    out += ["", "## Prices used (all synthetic unless stated)"]
    out += [
        f"- {p['ref']}: in {p['input_per_million']}, out {p['output_per_million']}, "
        f"cached {p['cached_per_million']} per million; source: {p['source']} ({p['source_date']})"
        for p in r["provenance"]["prices_used"]
    ]
    return "\n".join(out) + "\n"
