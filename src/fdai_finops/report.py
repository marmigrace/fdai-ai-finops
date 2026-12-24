"""Render the report dict as stable JSON and human-readable Markdown."""

import json
import re
from typing import Any

_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+")
_SPECIAL = re.compile(r"([\\|`\[\]!<>&*_~])")


def esc(value: object) -> str:
    """Make a data-derived value safe inside Markdown text and table cells."""
    text = _CONTROL.sub(" ", str(value))
    return _SPECIAL.sub(r"\\\1", text)


def to_json(report: dict[str, Any]) -> str:
    return json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def _ids(rows: list[dict[str, Any]]) -> str:
    return ", ".join(esc(x["event_id"]) for x in rows) or "none"


def to_markdown(r: dict[str, Any]) -> str:
    t, c, a = r["totals"], r["cost_per_outcome"], r["cost_per_outcome"]["assumptions"]
    out = [
        f"# AI usage cost report, {esc(r['period'])} ({esc(r['currency'])})",
        "",
        "SYNTHETIC data and prices. Not an invoice, not a real account.",
        "",
        f"Reconciliation status: **{esc(r['status']).upper()}**",
    ]
    out += [f"- {esc(reason)}" for reason in r["failure_reasons"]]
    out += [
        "",
        "## Totals (estimated from usage, price card applied)",
        f"- Estimated cost: {esc(t['estimated_cost'])}",
        f"- Allocated sum: {esc(t['allocated_sum'])}",
        f"- Unallocated (no team): {esc(t['unallocated'])}",
        f"- Usage records with no price: {esc(t['unpriced_events'])}",
        f"- Rounding: {esc(r['rounding'])}",
        "",
        "## Allocation",
        "| Team | Application | Model | Amount |",
        "|---|---|---|---|",
    ]
    out += [
        f"| {esc(x['team'])} | {esc(x['application'])} | {esc(x['model'])} | {esc(x['amount'])} |"
        for x in r["allocations"]
    ]
    rec = r["reconciliation"]
    out += [
        "",
        f"## Reconciliation against the export (tolerance {esc(rec['tolerance'])} per line)",
        "| Line | Estimate | Export | Difference | Within tolerance |",
        "|---|---|---|---|---|",
    ]
    out += [
        f"| {esc(x['name'])} | {esc(x['estimate'])} | {esc(x['export'])} "
        f"| {esc(x['difference'])} | {'yes' if x['within_tolerance'] else 'NO'} |"
        for x in rec["lines"]
    ]
    out += [
        "",
        "## Exceptions (reported, not hidden)",
        f"- Late arrivals (counted): {', '.join(esc(i) for i in r['late_arrivals']) or 'none'}",
        f"- Out of period (excluded): {_ids(r['out_of_period'])}",
        f"- Unpriced: {_ids(r['unpriced'])}",
        f"- Outcomes with no priced in-period usage (excluded): {c['outcomes_without_usage']}",
        "",
        "## Cost per successful task",
        f"- Denominator: {esc(c['denominator'])}",
        f"- Numerator: {esc(c['numerator'])}",
        f"- Outcomes: {esc(c['counts'])}",
        f"- Measured cost: {esc(c['measured_cost'])}",
        f"- Cost per successful task (measured only): {esc(c['cost_per_successful_task'] or 'n/a')}"
        + (f" ({esc(c['reason'])})" if c["reason"] else ""),
        f"- {esc(a['label'])}: human review cost {esc(a['human_review_cost'])}, "
        f"infra {esc(a['infra_cost_per_period'])}",
        "",
        "| Scenario | Assumption multiplier | Total | Per successful task |",
        "|---|---|---|---|",
    ]
    out += [
        f"| {esc(x['name'])} | {esc(x['assumption_multiplier'] or '-')} | {esc(x['total'])} "
        f"| {esc(x['cost_per_successful_task'] or 'n/a')} |"
        for x in c["scenarios"]
    ]
    out += ["", "## Prices used (all synthetic unless stated)"]
    out += [
        f"- {esc(p['ref'])}: in {esc(p['input_per_million'])}, out {esc(p['output_per_million'])}, "
        f"cached {esc(p['cached_per_million'])} per million; "
        f"source: {esc(p['source'])} ({esc(p['source_date'])})"
        for p in r["provenance"]["prices_used"]
    ]
    return "\n".join(out) + "\n"
