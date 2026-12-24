# AI usage cost report, 2026-11 (USD)

SYNTHETIC data and prices. Not an invoice, not a real account.

Reconciliation status: **PASS**

## Totals (estimated from usage, price card applied)
- Estimated cost: 20.08
- Allocated sum: 20.08
- Unallocated (no team): 0.50
- Usage records with no price: 0
- Rounding: 2 decimal places, round half to even, applied once at reporting; allocation lines use largest-remainder so they sum to the rounded total

## Allocation
| Team | Application | Model | Amount |
|---|---|---|---|
| UNALLOCATED | app-batch | model-small | 0.50 |
| team-alpha | app-search | model-large | 2.50 |
| team-alpha | app-search | model-small | 4.75 |
| team-beta | app-support | model-large | 9.33 |
| team-beta | app-support | model-small | 3.00 |

## Reconciliation against the export (tolerance 0.05 per line)
| Line | Estimate | Export | Difference | Within tolerance |
|---|---|---|---|---|
| model-large | 11.83 | 11.84 | 0.01 | yes |
| model-small | 8.25 | 8.25 | 0.00 | yes |
| TOTAL | 20.08 | 20.09 | 0.01 | yes |

## Exceptions (reported, not hidden)
- Late arrivals (counted): u-010
- Out of period (excluded): u-011
- Unpriced: none
- Outcomes with no priced in-period usage (excluded): 0

## Cost per successful task
- Denominator: successful outcomes (status == success) in the period
- Numerator: priced usage cost of every trace that has an outcome, incl. failed/unknown
- Outcomes: {'success': 6, 'failed': 1, 'unknown': 1}
- Measured cost: 20.08
- Cost per successful task (measured only): 3.35
- SYNTHETIC assumptions, not measured: human review cost 40.00, infra 5.00

| Scenario | Assumption multiplier | Total | Per successful task |
|---|---|---|---|
| measured\_only | - | 20.08 | 3.35 |
| measured\_plus\_assumed | 0.5 | 42.58 | 7.10 |
| measured\_plus\_assumed | 1 | 65.08 | 10.85 |
| measured\_plus\_assumed | 2 | 110.08 | 18.35 |

## Prices used (all synthetic unless stated)
- model-large@2026-01-01: in 10.00, out 30.00, cached 1.00 per million; source: synthetic: invented for fdai-ai-finops tests (2026-12-25)
- model-large@2026-11-16: in 8.00, out 24.00, cached 0.80 per million; source: synthetic: invented for fdai-ai-finops tests (price cut on 16 Nov) (2026-12-25)
- model-small@2026-01-01: in 0.50, out 1.50, cached 0.05 per million; source: synthetic: invented for fdai-ai-finops tests (2026-12-25)
