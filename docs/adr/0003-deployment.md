# ADR 0003: Deployment
Status: Proposed. Docker Compose for local PostgreSQL/services; Bicep for Azure services; static/deployed Next.js dashboard. Managed identity and Key Vault for deployed data access.

## Amendment (2026-12-25)
Amended 2026-12-25 to match the merged first slice (FDAI-05, see [ADR 0001](0001-language-framework.md) and [ADR 0002](0002-persistence.md)).

- Changed: the first slice runs as a local Python command line against a local DuckDB file or in memory. It has no database server and no service containers.
- Changed: Docker Compose and the `postgres` service in `compose.yaml` are not used by the first slice. They are a proposal for the later PostgreSQL option in ADR 0002, not approved for build.
- Changed: the local settings are CLI flags (`--fixtures`, `--out`, `--db`). The slice reads no environment variables, so `.env.example` holds no `DATABASE_URL`.
- Unchanged: Bicep for Azure services, the deployed Next.js dashboard, and managed identity with Key Vault for deployed data access. These remain proposals and are not built.