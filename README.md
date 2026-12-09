<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/hero-dark.svg">
  <img src="assets/readme/hero-light.svg" width="100%" alt="AI FinOps, part of the Forward-Deployed AI Lab, applies the FinOps Framework to AI: understand cost and usage (tokens, GPU hours, allocation, anomalies), optimise it (model choice, rates, caching), and quantify business value with unit economics such as cost per inference, cost per outcome and total cost of AI.">
</picture>

<h1 align="center">AI FinOps</h1>

<p align="center">
  <img src="https://img.shields.io/badge/lab-Forward--Deployed%20AI-2B6A8F?style=flat-square" alt="Forward-Deployed AI Lab">
  <img src="https://img.shields.io/badge/status-proposal%2C%20no%20code%20yet-B26B00?style=flat-square" alt="Status: proposal, no code yet">
  <img src="https://img.shields.io/badge/data-synthetic%20only-A0473A?style=flat-square" alt="Data: synthetic only">
  <img src="https://img.shields.io/badge/project-AI%20FinOps-5B6773?style=flat-square" alt="Project: AI FinOps">
</p>

<p align="center">
  <a href="#why-this-exists">Why</a> ·
  <a href="#how-it-will-work">How it works</a> ·
  <a href="#guardrails">Guardrails</a> ·
  <a href="#roadmap">Roadmap</a> ·
  <a href="#repository-map">Map</a> ·
  <a href="#part-of-the-forward-deployed-ai-lab">The lab</a>
</p>

**AI FinOps the FinOps Foundation way: understand AI cost and usage, optimise it, and quantify the business value it returns.**

*Where it's heading:* AI unit economics (cost per inference, cost per outcome, total cost of AI) tied to the value each AI product actually delivers.

> **Status:** architecture and contract proposal; nothing is implemented yet. Target organisation `forward-deployed-ai-lab`; current owner `marmigrace`. Everything below is the plan, not a result.

## Why this exists

AI spend is easy to see on an invoice and hard to explain anywhere else. Token counts don't match the bill, allocation rules live in someone's spreadsheet, and the business case quietly mixes measured costs with hoped-for benefits.

This project keeps every source record, prices usage with effective-dated price cards, reconciles estimates against cost exports within an explicit tolerance, and always reports measured, allocated and assumed values separately.

## How it will work

```mermaid
flowchart LR
    A["Synthetic APIM usage<br/>and cost exports"]
    B["Dated, verified<br/>price cards"]
    C["Decimal cost<br/>and allocation"]
    D["Reconcile within<br/>stated tolerance"]
    E(["Measured vs<br/>assumed, side by side"])
    A --> B --> C --> D --> E
    classDef step fill:#E3EEF5,stroke:#2B6A8F,color:#14202B
    classDef ok fill:#E2F2EA,stroke:#2E7D5B,color:#14202B
    class A,B,C,D step
    class E ok
```

**First slice:** Ingest synthetic usage and cost rows, apply a dated price card, calculate Decimal cost and allocation, reconcile within an explicit tolerance, and show measured against assumed output.

## Guardrails

- Use `Decimal` for money; currency and rounding are defined up front.
- Never invent prices or force a reconciliation.
- Original sources are preserved; reruns are deterministic.
- Benefit assumptions stay distinct from measured cost.
- Synthetic data only.

## Planned stack

Python 3.12 · FastAPI · PostgreSQL · dbt Core · Next.js/TypeScript · optional Power BI TMDL

Review the architecture, ADRs, contracts, threat model and milestones before implementing.

## Under the hood

Five design decisions are already written down as proposed ADRs:

| Decision | What was chosen |
|---|---|
| [Language and framework](docs/adr/0001-language-framework.md) | Python 3.12/FastAPI for ingestion and calculation |
| [Persistence](docs/adr/0002-persistence.md) | PostgreSQL stores immutable source usage/cost records, effective-dated prices, allocations and reconciliation runs |
| [Deployment](docs/adr/0003-deployment.md) | Docker Compose for local PostgreSQL/services |
| [Observability](docs/adr/0004-observability.md) | OpenTelemetry captures trace/request IDs, ingestion status, counts, latency and calculation version |
| [Data contracts and financial semantics](docs/adr/0005-contracts.md) | JSON Schema for usage and cost records, OpenAPI 3.1 for API |

**Quality gates already in `.github/workflows/`:** CI, CodeQL code scanning, container image scanning and a release workflow; most jobs only do real work once code exists. A dev container, Docker Compose file and `.env.example` are ready for local development.

**Engineering on show:** FinOps for AI, effective-dated pricing, Decimal-safe reconciliation, dbt modelling, separating facts from assumptions.

## Roadmap

| | Milestone |
|---|---|
| **M1** | Review schemas, currency/rounding, price provenance, reconciliation tolerance, privacy, and ADRs |
| **M2** | Local foundation: PostgreSQL, synthetic usage/export fixtures, API, dbt, CI, and documented source lineage |
| **M3** | First slice: ingest synthetic usage and cost rows, apply dated price card, calculate Decimal cost/allocation, reconcile within explicit tolerance, and show measured vs assumed output |
| **M4** | Add outcome metrics, dashboard, verified price import, forecast, security review, and Azure deployment. Never invent results or prices |

Full breakdown: [milestones](docs/roadmap/milestones.md).

## Repository map

| Read | Why |
|---|---|
| [Solution overview](docs/architecture/solution-overview.md) | Goal, components, data flow and boundaries |
| [Architecture decisions](docs/adr/) | Language, persistence, deployment, observability, contracts |
| Contracts | [`openapi.yaml`](contracts/openapi.yaml), [`usage-event.schema.json`](contracts/usage-event.schema.json) |
| [Threat model](docs/threat-model/README.md) | Trust boundaries and risks |
| [Case study requirements](docs/case-study/README.md) | What a published case study must show |
| Runbooks | [local development](docs/runbooks/local-development.md) |
| [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) | How to propose changes and report issues |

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

<p align="center"><a href="https://github.com/marmigrace"><img src="assets/readme/avatar.png" height="120" alt="Marmi's avatar, a marker caricature"></a><br><sub>Built by <a href="https://github.com/marmigrace">Marmi</a>: AI does the heavy lifting, plain code says pass or fail, and a person signs off.</sub></p>
