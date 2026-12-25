# Proposed milestones

## M1 — Review schemas, currency/rounding, price provenance, reconciliation tolerance, privacy, and ADRs.
## M2 — Local foundation: synthetic usage/export fixtures, CI, and documented source lineage. PostgreSQL, API and dbt are later options (see ADRs 0001 and 0002).
## M3 — First slice: ingest synthetic usage and cost rows, apply dated price card, calculate Decimal cost/allocation, reconcile within explicit tolerance, and show measured vs assumed output.
## M4 — Add outcome metrics, dashboard, verified price import, forecast, security review, and Azure deployment. Never invent results or prices.