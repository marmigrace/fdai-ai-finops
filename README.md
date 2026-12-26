<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/hero-dark.svg">
  <img src="assets/readme/hero-light.svg" width="100%" alt="AI FinOps, part of the Forward-Deployed AI Lab, applies the FinOps Framework to AI: understand cost and usage (tokens, GPU hours, allocation, anomalies), optimise it (model choice, rates, caching), and quantify business value with unit economics such as cost per inference, cost per outcome and total cost of AI.">
</picture>

<h1 align="center">AI FinOps</h1>

<p align="center">
  <img src="https://img.shields.io/badge/lab-Forward--Deployed%20AI-14202B?style=flat-square" alt="Forward-Deployed AI Lab">
  <img src="https://img.shields.io/badge/status-first%20slice%2C%20synthetic-2B6A8F?style=flat-square" alt="Status: first slice, synthetic data">
  <img src="https://img.shields.io/badge/data-synthetic%20only-5B6773?style=flat-square" alt="Data: synthetic only">
</p>

**AI FinOps the FinOps Foundation way: understand AI cost and usage, optimise it and quantify the business value it returns.**

**Status:** Active. The first slice works locally: it prices synthetic usage, allocates the cost to teams, reconciles it against a mock billing export and reports the cost per successful task. All prices and bills are invented, so no figure here describes a real AI cost.

*Where it's heading:* AI unit economics (cost per inference, cost per outcome and total cost of AI) tied to the value each AI product delivers. That way the next "why is the AI bill this big?" comes with an answer, not a shrug.

## Contents

- [Why this exists](#why-this-exists)
- [How it works](#how-it-works)
- [Guardrails](#guardrails)
- [Stack](#stack)
- [Roadmap](#roadmap)
- [Getting started](#getting-started)
- [Repository map](#repository-map)
- [Checks](#checks)
- [Contributing](#contributing)
- [Security](#security)
- [Licence](#licence)
- [Part of the Forward-Deployed AI Lab](#part-of-the-forward-deployed-ai-lab)

## Why this exists

One of my first jobs included looking after a payroll system. Nobody accepts "roughly right" on payday.

AI bills deserve the same care. This project follows the cost from the usage record to the team that spent it, and says so when the numbers don't match.

AI spend is easy to see on an invoice and hard to explain anywhere else. Token counts don't match the bill and allocation rules live in someone's spreadsheet. The business case quietly mixes measured costs with hoped-for benefits.

This project keeps every source record and prices usage with dated price cards. It reconciles the estimate against the export within a stated tolerance, and reports measured, allocated and assumed values separately.

**What it shows:** cost allocation, reconciliation and cost per result. I'm a FinOps Certified Practitioner and FOCUS Analyst.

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

Use `--fixtures DIR`, `--out DIR` and `--db FILE` to change the paths. The [local development runbook](docs/runbooks/local-development.md) lists the exit codes. The money rules, the tolerance and what is not proven are in [usage reconciliation](docs/architecture/usage-reconciliation.md).

## Repository map

| Read | Why |
|---|---|
| [`src/fdai_finops/`](src/fdai_finops/) and [`tests/`](tests/) | The command line and its tests |
| [`fixtures/`](fixtures/) | The synthetic usage, prices, outcomes and billing export |
| [Usage reconciliation](docs/architecture/usage-reconciliation.md) | What the slice does, its rules and what it does not prove |
| [Solution overview](docs/architecture/solution-overview.md) | Goal, components, data flow and boundaries |
| [Architecture decisions](docs/adr/) | Proposed decisions on language, persistence, deployment, observability and contracts |
| Contracts | [`usage-event.schema.json`](contracts/usage-event.schema.json) and [`openapi.yaml`](contracts/openapi.yaml), both proposals. The slice uses its own smaller record shapes |
| [Threat model](docs/threat-model/README.md) | Trust boundaries and risks |
| [Case study requirements](docs/case-study/README.md) | What a published case study must show |
| [Local development](docs/runbooks/local-development.md) | How to run the slice, and its limits |
| [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md) | How to propose changes and report issues |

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

The code and documentation are released under the [MIT License](LICENSE).

The artwork is not. The portrait (`assets/readme/avatar.png`, and where it appears in the two hero banners) and the picture of the dogs (`assets/readme/obie-and-yuki.jpg`) are all rights reserved, so please leave them out of anything you reuse.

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

<p align="center">
  <img src="assets/readme/obie-and-yuki.jpg" width="420" alt="Watercolour: Yuki, cream with red speckles, drops a biscuit into the smallest of three jars while Obie, black and tan, watches.">
  <br><sub>Yuki budgets the biscuits. Obie is the unplanned spend. Illustration AI-generated with Gemini.</sub>
</p>

<p align="center"><a href="https://github.com/marmigrace"><img src="assets/readme/avatar.png" height="120" alt="Marmi's avatar, a marker caricature"></a><br><sub>Built by <a href="https://github.com/marmigrace">Marmi</a>: AI does the heavy lifting, plain code says pass or fail, and a person signs off.</sub></p>
