# ADR 0002: Persistence
Status: Proposed. Amended 26 Dec 2026 to match the merged first slice (FDAI-05). Records are stored in a local DuckDB file or in memory. PostgreSQL is a later option, not approved for build.

## Decision
- The first slice stores immutable source usage, outcome and export records in DuckDB. Without `--db` the store is in memory. With `--db FILE` it is a local file, and that file is scratch space pinned to one set of inputs.
- Insert only. The same source ID with the same content is a duplicate and is ignored. The same source ID with different content is a conflict and fails the run. Nothing is updated or deleted.
- Preserve source payloads with access controls and never overwrite raw inputs.
- Hosted DuckDB is refused by design. The store accepts only a local file or `:memory:`. It rejects MotherDuck targets (`md:` and `motherduck:`) and any URL-style target (`://`, for example S3). Hosted DuckDB or MotherDuck is not approved.

## Amendment (26 Dec 2026)
The original decision named PostgreSQL for source records, effective-dated prices, allocations and reconciliation runs. The owner approved an amendment so this ADR matches what is merged.

- Changed: the store is DuckDB, not PostgreSQL. Effective-dated prices, allocations and reconciliation runs are computed in memory for now and are not persisted as separate tables.
- Later option, documented and not approved for build: PostgreSQL for the same immutable records and the tables listed above. Move to it only when one of these applies:
  - scale beyond a few thousand records per run (the slice is tested up to 2,000);
  - more than one writer. The DuckDB store assumes a single process;
  - hosted, multi-user use. Hosting DuckDB is refused by design (see above).
- Compose and the `postgres` service in `compose.yaml` are a proposal for that later step. They are not used by the first slice.

## Consequences
- No database server is needed to run or test the slice.
- Moving to PostgreSQL is a new ADR amendment and a storage change. The insert-only and fingerprint rules must carry over.
