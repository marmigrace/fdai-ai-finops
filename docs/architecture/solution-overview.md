# Solution overview

## Goal
Reconcile operational token usage with Azure cost exports; allocate costs to applications/teams and connect measured usage to outcomes without conflating assumptions and facts.

## Components
Python ingestion/calculation API; PostgreSQL raw and normalized records; dbt transformations; Next.js dashboard; optional Power BI TMDL. Inputs include APIM usage telemetry, dated price cards, cost exports, allocation rules and business outcomes.

## Invariants
Preserve source records; use Decimal; define currency/rounding; prices are effective-dated and verified or explicitly synthetic; reruns deterministic. Report usage-derived estimates and invoice/export values separately with documented tolerance. Keep benefits assumptions distinct from measured cost. Use synthetic data only.