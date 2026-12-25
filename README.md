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

**Status:** Active. The first slice works locally: it prices synthetic usage, allocates the cost to teams, reconciles it against a mock billing export and reports the cost per successful task. All prices and bills are invented, so no figure here describes a real AI cost.

The target organisation is `forward-deployed-ai-lab` and the current owner is `marmigrace`.

*Where it's heading:* AI unit economics (cost per inference, cost per outcome and total cost of AI) tied to the value each AI product delivers. That way the next "why is the AI bill this big?" comes with an answer, not a shrug.

## Contents

- [Why this exists](#why-this-exists)
- [How it works](#how-it-works)
- [Guardrails](#guardrails)
- [Stack](#stack)
- [Roadmap](#roadmap)
- [Getting started](#getting-started)
- [Repository map](#repository-map)
- [Under the hood](#under-the-hood)
- [Checks](#checks)
- [Contributing](#contributing)
- [Security](#security)
- [Licence](#licence)
- [Part of the Forward-Deployed AI Lab](#part-of-the-forward-deployed-ai-lab)

## Why this exists

AI spend is easy to see on an invoice and hard to explain anywhere else. Token counts don't match the bill and allocation rules live in someone's spreadsheet. The business case quietly mixes measured costs with hoped-for benefits.

This project keeps every source record and prices usage with dated price cards. It reconciles the estimate against the export within a stated tolerance, and reports measured, allocated and assumed values separately.

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/diagrams/readme-flow-dark.excalidraw.svg">
  <img alt="Flow from left to right: synthetic API Management usage and cost exports, then dated, verified price cards, then decimal cost and allocation, then reconciliation within a stated tolerance, ending in measured and assumed figures side by side." src="./docs/diagrams/readme-flow-light.excalidraw.svg">
</picture>

The diagram shows the full design. This is what exists today:

| Step | Today | Planned |
|---|---|---|
| Usage | Synthetic usage records from a file | Telemetry from the AI gateway |
| Prices | An invented price card with dates and a source for each price | Verified price import |
| Storage | DuckDB, in memory or in a local file | PostgreSQL is a later option |
| Allocation | By team, application and model. Usage with no team is shown as unallocated | |
| Reconciliation | Against a mock export, within 0.05 USD a line. A mismatch fails the run | Real Azure cost exports |
| Value | Cost per successful task, with assumed costs shown apart | More outcome metrics and a forecast |
| Output | A JSON report and a Markdown report | A dashboard |

## Guardrails

- Use `Decimal` for money. Currency and rounding are defined up front.
- Never invent a price for a model or force a reconciliation. A model with no price fails the run. The sample prices are labelled synthetic.
- Original sources are preserved and reruns are deterministic.
- Benefit assumptions stay distinct from measured cost.
- Synthetic data only.

## Stack

**In use:** Python 3.12, uv, DuckDB, pytest, Ruff and mypy.

**Proposed:** a Next.js dashboard and an optional Power BI model.

**Later options, not approved for build:** FastAPI, PostgreSQL and dbt Core. Hosted DuckDB and MotherDuck are refused by design.

## Roadmap

| | Milestone | State |
|---|---|---|
| **M1** | Schemas, money rules, price provenance, tolerance, privacy and ADRs | Written. The ADRs are still marked Proposed |
| **M2** | Local foundation: synthetic fixtures, CI and documented source lineage | Built |
| **M3** | First slice: price, allocate and reconcile, with measured and assumed output | Built on synthetic data |
| **M4** | Outcome metrics, dashboard, verified prices, forecast, security review and Azure deployment | Cost per successful task is built. The rest is planned |

The full breakdown is in the [milestones](docs/roadmap/milestones.md).

## Getting started

You need [uv](https://docs.astral.sh/uv/). It installs Python 3.12 and the pinned dependencies for you. After that, the slice runs offline: no cloud access, no accounts and no spend.

```sh
uv sync --all-extras
PYTHONPATH=src uv run python -m fdai_finops
```

The run ends with `reconciliation: pass`. It reads [`fixtures/`](fixtures/) and writes `report.json` and `report.md` to `examples/reports/`. The [committed report](examples/reports/report.md) is the same output.

| Exit code | Meaning |
|---|---|
| 0 | The reconciliation passed |
| 1 | The reconciliation failed: out of tolerance, or usage with no price |
| 2 | The input is invalid, such as a currency mismatch or a conflicting record |

Use `--fixtures DIR`, `--out DIR` and `--db FILE` to change the paths. The money rules, the tolerance and what is not proven are in [usage reconciliation](docs/architecture/usage-reconciliation.md).

## Repository map

| Read | Why |
|---|---|
| [`src/fdai_finops/`](src/fdai_finops/) and [`tests/`](tests/) | The command line and its tests |
| [`fixtures/`](fixtures/) | The synthetic usage, prices, outcomes and billing export |
| [Usage reconciliation](docs/architecture/usage-reconciliation.md) | What the slice does, its rules and what it does not prove |
| [Solution overview](docs/architecture/solution-overview.md) | Goal, components, data flow and boundaries |
| [Architecture decisions](docs/adr/) | Language, persistence, deployment, observability, contracts |
| Contracts | [`usage-event.schema.json`](contracts/usage-event.schema.json) and [`openapi.yaml`](contracts/openapi.yaml), both proposals. The slice uses its own smaller record shapes |
| [Threat model](docs/threat-model/README.md) | Trust boundaries and risks |
| [Case study requirements](docs/case-study/README.md) | What a published case study must show |
| [Local development](docs/runbooks/local-development.md) | How to run the slice, and its limits |
| [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md) | How to propose changes and report issues |

## Under the hood

Five design decisions are written down as proposed ADRs. Some describe parts that aren't built yet:

| Decision | What was chosen |
|---|---|
| [Language and framework](docs/adr/0001-language-framework.md) | Python 3.12 command line for ingestion and calculation (amended to match the slice; FastAPI is a later option) |
| [Persistence](docs/adr/0002-persistence.md) | Local DuckDB file or in memory for immutable source records (amended to match the slice; PostgreSQL is a later option, hosted DuckDB is refused) |
| [Deployment](docs/adr/0003-deployment.md) | Local command line with no services (amended to match the slice; Docker Compose for PostgreSQL is a later option) |
| [Observability](docs/adr/0004-observability.md) | OpenTelemetry captures trace/request IDs, ingestion status, counts, latency and calculation version |
| [Data contracts and financial semantics](docs/adr/0005-contracts.md) | JSON Schema for usage and cost records, OpenAPI 3.1 for API |

## Checks

```sh
python3 scripts/check.py
```

This checks local Markdown links, lint, types and tests. CI repeats the lint, type and test steps on every pull request, and adds a dependency audit and a secret scan. CodeQL and container scanning are started by hand.

## Contributing

This is a solo-maintained repository. Raise an issue first, then open a pull request that closes it. Read [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md) before you start.

## Security

Report a suspected vulnerability privately, as [SECURITY.md](SECURITY.md) describes.

## Licence

Released under the [MIT License](LICENSE).

## Part of the Forward-Deployed AI Lab

Nine small, honest projects that show how AI gets deployed inside an enterprise: governed, measured and safe to run.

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
