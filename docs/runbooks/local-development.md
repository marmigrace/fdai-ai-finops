# Local development runbook

Use synthetic APIM usage and cost-export fixtures only. The first slice needs no database server. `make up` and `make down` start and stop the later PostgreSQL option, which the slice does not use; run them only once that option is implemented. Keep source, allocated, and assumed values separate; never use real tenant exports locally.

## Run the first slice (FDAI-05, no PostgreSQL needed)

```bash
uv sync --all-extras
PYTHONPATH=src uv run python -m fdai_finops --fixtures fixtures --out examples/reports
uv run pytest
uv run pip-audit   # dev extra, as in CI
python3 scripts/check.py
```

Exit code 0 = reconciliation passed, 1 = failed (see the reasons on stderr and in `report.json`), 2 = bad input (conflicting record, mixed currency, wrong period). Pass `--db path.duckdb` to keep the raw store. It is scratch only: pinned to one set of inputs and refused (exit 2) if inputs or config change. A rerun on the same inputs adds nothing. Delete the file to clean up. Details: [usage reconciliation](../architecture/usage-reconciliation.md).
