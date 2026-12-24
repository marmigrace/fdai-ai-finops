# Local development runbook

Proposal stage: use synthetic APIM usage and cost-export fixtures only. After implementation, start PostgreSQL with `make up`, run deterministic calculation/reconciliation tests, and stop with `make down`. Keep source, allocated, and assumed values separate; never use real tenant exports locally.

## Run the first slice (FDAI-05, no PostgreSQL needed)

```bash
uv sync --all-extras
PYTHONPATH=src uv run python -m fdai_finops --fixtures fixtures --out examples/reports
uv run pytest
uv run pip-audit   # dev extra, as in CI
python3 scripts/check.py
```

Exit code 0 = reconciliation passed, 1 = failed (see the reasons on stderr and in `report.json`), 2 = bad input (conflicting record, mixed currency, wrong period). Pass `--db path.duckdb` to keep the raw store. It is scratch only: pinned to one set of inputs and refused (exit 2) if inputs or config change. A rerun on the same inputs adds nothing. Delete the file to clean up. Details: [usage reconciliation](../architecture/usage-reconciliation.md).
