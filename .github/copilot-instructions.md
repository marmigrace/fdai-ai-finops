# Repository instructions

Read [AGENTS.md](../AGENTS.md) first, starting with its Start here section.

Review architecture, ADRs, schemas and threat model before writing code. Use Python 3.12 with DuckDB and a plain CLI; FastAPI, PostgreSQL and dbt are later slices (see the ADRs), and TypeScript/Next.js is for a dashboard only. Use `Decimal` for all money; define currency/rounding explicitly. Price cards are effective-dated from verified sources or clearly labeled synthetic fixtures; never invent prices.

Preserve original usage and invoice records. Reconcile token telemetry with Azure cost exports as distinct data sources; do not treat them as interchangeable or tune calculations to force agreement. Make recalculation deterministic and allocation auditable. Separate measured cost, allocated cost, and assumed benefit. Keep personal/tenant data synthetic and redact credentials.