# Week 5 — Practical Cases Evaluation

## Evaluation summary

| Run | Cases evaluated | Correct | Partial | Incorrect | Score |
|---|---:|---:|---:|---:|---:|
| Run 1 | 5 | 5 | 0 | 0 | 5/5 |
| Run 2 | 5 | 4 | 1 | 0 | 4/5 |
| Total | 10 | 9 | 1 | 0 | 9/10 |

All five cases were manually reviewed. Run 1: all five answers judged correct (`yes`). Run 2: four correct; case 3 judged partial (cause: generation) because the answer starts with the French value (10 months) and does not say that the Arabic edition (6 months) is the reference.

## Case-by-case results

| Case | Expected result | Run 1 | Run 2 |
|---|---|---|---|
| 1 — Overtime pay | 5 overtime hours; minimum 4,500 DA with 50% increase | Yes | Yes |
| 2 — Annual leave | 2.5 days × 6 months = 15 calendar days | Yes | Yes |
| 3 — Arabic/French divergence | Arabic edition: 6 months; French edition: 10 months; reduced confidence | Yes | Partial |
| 4 — Compensation | 6 × 50,000 DA = 300,000 DA minimum | Yes | Yes |
| 5 — Missing work duration | Exact leave days cannot be calculated without months worked | Yes | Yes |

## Run 2 technical checks

- Five cases evaluated.
- All five generations returned `finish_reason = stop`.
- Answer lengths: 796, 552, 534, 920, and 1,738 characters.
- Manual judgments and explanations are stored in `cas_pratiques_eval_s5_run2.json`.
- The final `cas_pratiques_eval.json` contains the annotated Run 2 results.

## Notes

- Run 1 and Run 2 are preserved in separate JSON files.
- Run 1 was evaluated after the R11/R12 implementation; it should not be interpreted as a pre-implementation baseline.
- R11 performs the overtime calculation in code.
- R12 warns about the Arabic/French divergence and prioritizes the Arabic edition in the practical case.
