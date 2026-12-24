# Usage allocation, reconciliation and cost per outcome (FDAI-05 first slice)

Status: mock-tested on synthetic data. Nothing here is measured against a real bill, and nothing here is production-ready.

## What the slice does

```
fixtures/usage_events.jsonl ─┐
fixtures/price_card.json ────┤                      ┌─ allocation (team, application, model)
fixtures/outcomes.jsonl ─────┼─> DuckDB raw store ──┼─ reconciliation against the export
fixtures/billing_export.csv ─┘   (insert only)      └─ cost per successful task + sensitivity
```

Run it with the commands in the [README](../../README.md#getting-started). Output: `report.json` (machine) and `report.md` (human), committed as examples in [`examples/reports/`](../../examples/reports/).

## Deviations from the proposed ADRs (owner decision, 25 Dec 2026)

[ADR 0001](../adr/0001-language-framework.md) and [ADR 0002](../adr/0002-persistence.md) propose FastAPI, PostgreSQL and dbt. For this slice the owner approved Python 3.12, uv, mock export fixtures and DuckDB as the store. No API, no PostgreSQL, no dbt. The ADRs are unchanged and still "Proposed"; if the project keeps DuckDB, they need an owner-approved amendment.

## Local stub contract (not the published contract)

FDAI-01 (usage metadata) and FDAI-02 (outcomes) are not merged. [`src/fdai_finops/models.py`](../../src/fdai_finops/models.py) defines the smallest shape this slice needs. The published, protected [`contracts/usage-event.schema.json`](../../contracts/usage-event.schema.json) is untouched.

| Record | Fields | Notes |
|---|---|---|
| Usage | `event_id`, `trace_id`, `application_id`, `team_id` (nullable), `model`, `deployment`, `input_tokens`, `output_tokens`, `cached_tokens`, `event_time` (UTC), `ingested_at` (UTC), `evaluation_run_id` (nullable) | `input_tokens` excludes `cached_tokens`; cached tokens have their own rate |
| Outcome | `outcome_id`, `trace_id`, `evaluation_run_id`, `status` (`success`, `failed`, `unknown`), `human_review_minutes` | Joined to usage by `trace_id`. Review minutes are a synthetic assumption input |
| Export line | `line_id`, `period`, `model`, `amount`, `currency` | Invoice-like, one line per model per period |

Gaps against the published schema, to raise as a contract amendment (not done here): `event_id` (idempotency key), `team_id` (allocation), `ingested_at` (late detection), `evaluation_run_id` (link to FDAI-02). A contract test (`tests/contract/test_stub_contract.py`) pins which fields are shared and which are stub-only.

## Money rules

- `Decimal` only. Floats in money fields are refused at parse time. Fixtures hold amounts and rates as strings.
- Currency is configured per run (`fixtures/config.json`). A price card, export line or total in another currency raises `CurrencyMismatchError`. There is no conversion.
- Rounding: 2 decimal places, round half to even, applied once at the reporting edge. Event costs are kept exact (unrounded) until then.
- Allocation lines are rounded with largest remainder so they sum exactly to the rounded total. Ties break by key order, so output does not depend on input order.
- Cost per successful task is also reported at 2 decimal places. That is coarse for small unit costs; it follows the owner's 2 decimal rule.

## Price provenance

Each price entry needs `source`, `source_date`, `effective_from`, optional `effective_to` (exclusive) and a `synthetic` flag. A missing source is a load error. Two entries for one model with overlapping periods are an error, not a tie-break. A model with no price on the event date is reported under `unpriced` and makes the status `fail`. A price is never guessed. All prices in this repository are invented: `synthetic: true`, model names match no vendor.

## Reconciliation tolerance

Rule: `abs(export - estimate) <= abs_tolerance`, on amounts rounded to 2 decimal places, checked for each model line and for the total. The value is `0.05` USD (synthetic) in `fixtures/config.json`. It is an absolute amount, chosen for the fixtures, and has no real-world basis yet. The status is `pass` only if every line is within tolerance and no usage is unpriced. Otherwise `fail`: the report lists the reasons, the CLI exits 1, and `raise_for_status` raises `ReconciliationFailedError`. Calculations are never adjusted to force a match.

## Input limits and storage

- Decimal text is plain digits only (no exponent, underscore or plus sign), at most 12 integer and 12 fractional digits, and no more than 1,000,000,000 in magnitude. Token counts are 0 to 10^12. Identifiers, model names and price sources are at most 200 characters with no control characters. Digits are ASCII only. The model name `TOTAL` is reserved (it is the summary row in reconciliation) and is rejected. Surrounding spaces in text fields are stripped before hashing, so `u-001 ` and `u-001` are the same record.
- All inputs are read and validated first (including export currency and period), then stored in one DuckDB transaction. Any error rolls back, so a bad file stores nothing. Error messages give the kind, file, record index and a truncated hash, not record contents.
- A `--db` file is scratch space. It records a fingerprint of the inputs and config and refuses a run with different ones, or a file that has records but no fingerprint, so stale records cannot mix into a later report. Only local files and `:memory:` are accepted: `md:`, `motherduck:` and `://` targets are refused. A bad `--db` or `--out` path prints `FAILED:` and exits 2.
- Markdown output escapes every data-derived value (control characters collapsed, `\ | ` [ ] ! < > & * _ ~` escaped). The JSON report is the source of truth.

## Exception handling

| Case | Behaviour |
|---|---|
| Exact duplicate record (same ID, same content) | Ignored, counted in `duplicates_ignored`. Totals do not change |
| Same ID, different content | `IngestConflictError`, exit 2, nothing stored. Raw records never change |
| Usage ingested after `late_cutoff` | Counted, listed in `late_arrivals`. A rerun after a late arrival changes the result visibly |
| Usage outside the period | Excluded from totals, listed in `out_of_period` with its cost |
| No `team_id` | Allocated to `UNALLOCATED`, reported in `totals.unallocated` |
| Export for a model with no usage, or a model line out of tolerance | Status `fail` |
| Export in another currency or for another period | Error, exit 2 |

## Cost per successful task

- Denominator: outcomes with `status == success` in the period.
- Numerator: priced usage cost of every trace that has an outcome, including failed and unknown ones. Successes carry the cost of waste.
- No successful outcomes: the value is `null` with `reason: no_successful_outcomes`. No division happens.
- Unknown outcomes are counted separately and are not in the denominator.
- Assumptions (synthetic, labelled in the report): human review cost (minutes x hourly rate) and a fixed infra cost per period. They are never mixed into measured cost. Scenarios show measured only and measured plus assumptions at multipliers 0.5, 1 and 2.
- At most one outcome per `trace_id` (more is a validation error, exit 2), so a trace cost is counted once. An outcome whose trace has no priced in-period usage is excluded from every figure and makes the status `fail`.
- Usage with no outcome is in the allocation and reconciliation, but not in this numerator.

## Fixture arithmetic (what the golden tests assert)

Prices per million tokens (synthetic): small 0.50 in, 1.50 out, 0.05 cached. Large 10.00 / 30.00 / 1.00 until 15 Nov, 8.00 / 24.00 / 0.80 from 16 Nov.

| Event | Cost |
|---|---|
| u-001 small 2M in, 0.5M out | 1.00 + 0.75 = 1.75 |
| u-002 small 1M in, 0.2M out, 4M cached | 0.50 + 0.30 + 0.20 = 1.00 |
| u-003 large 100k in, 50k out (10 Nov, old price) | 1.00 + 1.50 = 2.50 |
| u-004 large 200k in, 100k out (20 Nov, new price) | 1.60 + 2.40 = 4.00 |
| u-005 large 333,333 in, 111,111 out (new price) | 2.666664 + 2.666664 = 5.333328 |
| u-006 small 3M in, 1M out | 1.50 + 1.50 = 3.00 |
| u-007 small 1M in, no team | 0.50 (unallocated) |
| u-010 small 1M in, 1M out, ingested late | 0.50 + 1.50 = 2.00 |
| u-001 (repeated line) | ignored |
| u-011 (31 Oct) | excluded, reported |

Sum 20.083328, rounded 20.08. Small lines 8.25, large 11.833328 (11.83). Export: small 8.25, large 11.84 (listed twice, counted once), total 20.09, difference 0.01, within 0.05. Cost per successful task: 20.083328 / 6 = 3.347221..., reported 3.35.

## Adapter to gateway telemetry and evaluation runs

Not built. The seam is the `UsageRecord` and `OutcomeRecord` parsers: when FDAI-01 and FDAI-02 publish contracts, add a mapping from their fields to these two shapes. `trace_id` joins usage to outcomes and `evaluation_run_id` is carried through to the provenance section. Until then this is a plan, not a tested integration.

## Not proven

- Behaviour against any real billing export, real prices or real gateway telemetry.
- The tolerance value is a fixture choice, not a validated threshold.
- Scale beyond a few thousand records (one test runs 2,000).
- Concurrent writers to one DuckDB file. The store assumes a single process.
