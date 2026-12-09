# Local development runbook

Proposal stage: use synthetic APIM usage and cost-export fixtures only. After implementation, start PostgreSQL with `make up`, run deterministic calculation/reconciliation tests, and stop with `make down`. Keep source, allocated, and assumed values separate; never use real tenant exports locally.