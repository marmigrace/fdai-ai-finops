# ADR 0001: Language and framework
Status: Proposed. Amended 26 Dec 2026 to match the merged first slice (FDAI-05). Python 3.12 with a plain command line; FastAPI and dbt Core are later options, not approved for build.

## Decision
- Python 3.12, managed with uv. The first slice is a plain Python command line (`python -m fdai_finops`) with DuckDB as its only runtime dependency. There is no web framework and no SQL transformation layer.
- Use Decimal for money, with currency and rounding defined up front.
- Next.js strict TypeScript for the dashboard stays proposed. Nothing is built yet.

## Amendment (26 Dec 2026)
The original decision named Python 3.12/FastAPI for ingestion and calculation, Next.js for the UI and dbt Core for transformations. The owner approved an amendment so this ADR matches what is merged.

- Changed: ingestion and calculation run in the plain Python CLI, not a FastAPI service. Transformations are Python code, not dbt models.
- Later options, documented and not approved for build:
  - FastAPI, when a network API has a real consumer. The first slice has none.
  - dbt Core, when SQL models need to be shared or scheduled and the store has moved off DuckDB (see [ADR 0002](0002-persistence.md)).

## Consequences
- The slice runs with no server, account or network access. Its tests run offline.
- Adding an API or dbt later changes this ADR again. It does not change the calculation rules in [ADR 0005](0005-contracts.md).
