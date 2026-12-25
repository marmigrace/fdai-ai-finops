<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/hero-dark.svg">
  <img src="assets/readme/hero-light.svg" width="100%" alt="AI FinOps, part of the Forward-Deployed AI Lab, applies the FinOps Framework to AI: understand cost and usage (tokens, GPU hours, allocation, anomalies), optimise it (model choice, rates, caching), and quantify business value with unit economics such as cost per inference, cost per outcome and total cost of AI.">
</picture>

<h1 align="center">AI FinOps</h1>

<p align="center">
  <img src="https://img.shields.io/badge/lab-Forward--Deployed%20AI-2B6A8F?style=flat-square" alt="Forward-Deployed AI Lab">
  <img src="https://img.shields.io/badge/status-first%20slice%2C%20synthetic-B26B00?style=flat-square" alt="Status: first slice, synthetic data">
  <img src="https://img.shields.io/badge/data-synthetic%20only-A0473A?style=flat-square" alt="Data: synthetic only">
  <img src="https://img.shields.io/badge/project-AI%20FinOps-5B6773?style=flat-square" alt="Project: AI FinOps">
</p>

**AI FinOps the FinOps Foundation way: understand AI cost and usage, optimise it and quantify the business value it returns.**

It's heading towards AI unit economics (cost per inference, cost per outcome and total cost of AI) tied to the value each AI product delivers. That way the next "why is the AI bill this big?" comes with an answer, not a shrug.

**Status:** Active. A first slice runs locally on synthetic data: allocation, reconciliation against a mock billing export and cost per successful task. The API, dbt and dashboard are still a proposal, and PostgreSQL is a later option. Nothing is measured against real bills.

The target organisation is `forward-deployed-ai-lab` and the current owner is `marmigrace`. The slice described under [Getting started](#getting-started) is implemented and tested on synthetic data. Everything else below is a plan.

## Contents

- [Why this exists](#why-this-exists)
- [How it will work](#how-it-will-work)
- [Guardrails](#guardrails)
- [Planned stack](#planned-stack)
- [Roadmap](#roadmap)
- [Getting started](#getting-started)
- [Repository map](#repository-map)
- [Under the hood](#under-the-hood)
- [Contributing](#contributing)
- [Licence](#licence)
- [Part of the Forward-Deployed AI Lab](#part-of-the-forward-deployed-ai-lab)

## Why this exists

AI spend is easy to see on an invoice and hard to explain anywhere else. Token counts don't match the bill and allocation rules live in someone's spreadsheet. The business case quietly mixes measured costs with hoped-for benefits.

This project will keep every source record and price usage with effective-dated price cards. It will reconcile estimates against cost exports within an explicit tolerance and always report measured, allocated and assumed values separately.

## How it will work

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/diagrams/readme-flow-dark.excalidraw.svg">
  <img alt="Flow from left to right: synthetic API Management usage and cost exports, then dated, verified price cards, then decimal cost and allocation, then reconciliation within a stated tolerance, ending in measured and assumed figures side by side." src="./docs/diagrams/readme-flow-light.excalidraw.svg">
</picture>

The first slice will ingest synthetic usage and cost rows, apply a dated price card and calculate Decimal cost and allocation. It will then reconcile within an explicit tolerance and show measured against assumed output.

## Guardrails

- Use `Decimal` for money. Currency and rounding are defined up front.
- Never invent prices or force a reconciliation.
- Original sources are preserved and reruns are deterministic.
- Benefit assumptions stay distinct from measured cost.
- Synthetic data only.

## Planned stack

The first slice uses Python 3.12 with uv, a plain command line, DuckDB, pytest, Ruff and mypy. Proposed: Next.js/TypeScript dashboard and optional Power BI TMDL. Later options, not approved for build: FastAPI, PostgreSQL and dbt Core. Hosted DuckDB or MotherDuck is refused by design and is not approved.

## Roadmap

| | Milestone |
|---|---|
| **M1** | Review schemas, currency/rounding, price provenance, reconciliation tolerance, privacy, and ADRs |
| **M2** | Local foundation: synthetic usage/export fixtures, CI, and documented source lineage. PostgreSQL, API and dbt are later options (see the ADRs) |
| **M3** | First slice: ingest synthetic usage and cost rows, apply dated price card, calculate Decimal cost/allocation, reconcile within explicit tolerance, and show measured vs assumed output |
| **M4** | Add outcome metrics, dashboard, verified price import, forecast, security review, and Azure deployment. Never invent results or prices |

The full breakdown is in the [milestones](docs/roadmap/milestones.md).

## Getting started

Needs [uv](https://docs.astral.sh/uv/) and Python 3.12. No cloud access, no accounts, no spend.

```bash
uv sync --all-extras                          # pinned by uv.lock
PYTHONPATH=src uv run python -m fdai_finops   # reads fixtures/, writes examples/reports/
uv run pytest                                 # 172 tests
python3 scripts/check.py                      # the full local check
```

The run reads the synthetic fixtures in [`fixtures/`](fixtures/), stores raw records in DuckDB, and writes `report.json` and `report.md`. It exits 0 on a passing reconciliation, 1 when the reconciliation fails (out of tolerance or unpriced usage) and 2 on bad input such as a currency mismatch or a conflicting record. Use `--fixtures DIR`, `--out DIR` and `--db FILE` to change the paths. A `--db` file is scratch space: it is pinned to one set of inputs and refused if they change. How the numbers are worked out, the stub contract, the rounding and tolerance rules and what is not proven: [usage reconciliation](docs/architecture/usage-reconciliation.md). A committed example is in [`examples/reports/report.md`](examples/reports/report.md).

The first slice needs no database server. For the later PostgreSQL option, see [local development](docs/runbooks/local-development.md).

## Repository map

| Read | Why |
|---|---|
| [Solution overview](docs/architecture/solution-overview.md) | Goal, components, data flow and boundaries |
| [Usage reconciliation](docs/architecture/usage-reconciliation.md) | What the first slice does, its rules and what it does not prove |
| [Architecture decisions](docs/adr/) | Language, persistence, deployment, observability, contracts |
| Contracts | [`openapi.yaml`](contracts/openapi.yaml), [`usage-event.schema.json`](contracts/usage-event.schema.json) |
| [Threat model](docs/threat-model/README.md) | Trust boundaries and risks |
| [Case study requirements](docs/case-study/README.md) | What a published case study must show |
| Runbooks | [local development](docs/runbooks/local-development.md) |
| [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md) | How to propose changes and report issues |

## Under the hood

Five design decisions are already written down as proposed ADRs:

| Decision | What was chosen |
|---|---|
| [Language and framework](docs/adr/0001-language-framework.md) | Python 3.12 command line for ingestion and calculation (amended to match the slice; FastAPI is a later option) |
| [Persistence](docs/adr/0002-persistence.md) | Local DuckDB file or in memory for immutable source records (amended to match the slice; PostgreSQL is a later option, hosted DuckDB is refused) |
| [Deployment](docs/adr/0003-deployment.md) | Local command line with no services (amended to match the slice; Docker Compose for PostgreSQL is a later option) |
| [Observability](docs/adr/0004-observability.md) | OpenTelemetry captures trace/request IDs, ingestion status, counts, latency and calculation version |
| [Data contracts and financial semantics](docs/adr/0005-contracts.md) | JSON Schema for usage and cost records, OpenAPI 3.1 for API |

The quality gates already in `.github/workflows/` are CI, CodeQL code scanning, container image scanning and a release workflow. Most jobs only do real work once code exists. A dev container is ready for local development. The Docker Compose file is for the later PostgreSQL option and is not used by the first slice. `.env.example` lists the local settings; the first slice needs none.

## Contributing

Changes start with an issue. Open a pull request that closes it, and run `make lint typecheck test` before you push. Read [AGENTS.md](AGENTS.md) for the agent instructions and [CONTRIBUTING.md](CONTRIBUTING.md) for the contribution rules. To report a suspected vulnerability, follow [SECURITY.md](SECURITY.md).

## Licence

No licence is granted. All rights reserved.

## Part of the Forward-Deployed AI Lab

Nine small, honest projects that show how AI gets deployed inside an enterprise.

| | Project | What it shows |
|---|---|---|
|  | [Enterprise RAG](https://github.com/marmigrace/fdai-enterprise-rag) | Policy answers with verified citations |
|  | [Agentic Workflows](https://github.com/marmigrace/fdai-agentic-workflows) | Durable investigations, human-approved writes |
|  | [Multi-Agent Research](https://github.com/marmigrace/fdai-multi-agent-research) | Cited reports; does more agents help? |
|  | [LLM Evaluation](https://github.com/marmigrace/fdai-llm-evaluation) | Reproducible evals for RAG and agents |
|  | [AI Gateway](https://github.com/marmigrace/fdai-ai-gateway) | One governed front door to model APIs |
| ⭐ | **AI FinOps** | What AI costs, and what it delivered |
|  | [Incident Investigator](https://github.com/marmigrace/fdai-incident-investigator) | Read-only, evidence-backed incident analysis |
|  | [Enterprise Integration](https://github.com/marmigrace/fdai-enterprise-integration) | Event-driven contract processing |
|  | [FDAI Portfolio](https://github.com/marmigrace/fdai-portfolio) | The catalogue and case studies for all nine |

---

<p align="center"><img src="assets/readme/obie-and-yuki.png" width="120" alt="Cartoon sticker of two long-haired dachshunds peeking over a laptop that shows a green tick: Yuki, cream with red speckles, on the left and Obie, black and tan, on the right. AI-generated with Gemini."><br><sub>Code review by Yuki (left) and Obie (right). Their approval process is mostly snacks. Illustration AI-generated with Gemini.</sub></p>

<p align="center"><a href="https://github.com/marmigrace"><img src="assets/readme/avatar.png" height="120" alt="Marmi's avatar, a marker caricature"></a><br><sub>Built by <a href="https://github.com/marmigrace">Marmi</a>: AI does the heavy lifting, plain code says pass or fail, and a person signs off.</sub></p>
