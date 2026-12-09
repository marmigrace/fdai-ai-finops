# fdai-ai-finops

Auditable AI usage, cost allocation, reconciliation, and business-outcome analytics.

**Status:** Architecture/data-contract proposal; no calculations or dashboard yet. Target organization `forward-deployed-ai-lab`; current owner `marmigrace`.

Use Python 3.12, FastAPI, PostgreSQL, dbt Core, Next.js/TypeScript, and `Decimal` for monetary values. Ingest synthetic APIM usage events and sample Azure Cost Management exports. Preserve original sources. Never invent prices or force reconciliation; separate measured, allocated, and assumed values. Review ADRs, schemas, threat model, and milestones before implementing.