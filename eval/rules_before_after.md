# Week 5 - Rules Before / After Evaluation

## 1. Benchmark scope

- Dataset: 26 in-scope questions.
- Same question set used for Before and After.
- Before and After trigger counts are calculated from the corresponding evaluation files.
- R11 and R12 are evaluated separately through the five practical cases because they were not triggered by the 26 general benchmark questions.

## 2. Overall answer judgments

| Judgment | Before | After |
|---|---:|---:|
| Improved | 12 | 9 |
| Same / Identical | 12 | 15 |
| Degraded | 2 | 2 |
| Total | 26 | 26 |

`identical` in the Before file is normalized as `same` for comparison.

## 3. Questions with changed judgments

| Question | Before | After | Observation |
|---|---|---|---|
| Q2 | Improved | Same | No rule triggered; answers cover essentially the same obligations. |
| Q3 | Improved | Same | Main inspection-work powers remain covered; difference is mainly wording. |
| Q5 | Improved | Degraded | Procedural sequence became less precise. The answer places the inspector referral after conciliation without sufficient legal basis. |
| Q8 | Improved | Same | Same annual-leave calculation; difference is mainly presentation. |
| Q9 | Same | Degraded | Irrelevant overtime reference (Article 31) and insufficiently supported remedies were introduced. |
| Q14 | Degraded | Improved | Better presentation of modified Articles 114 and 115. |
| Q16 | Same | Improved | Adds Article 157 as a reference identifying Law 90-11 and its date. |
| Q17 | Same | Improved | Explicitly identifies Articles 1 and 2 of Law 91-29 and the amendment to Article 73. |
| Q19 | Improved | Same | Still fails to identify the added article numbers under Law 22-16. |
| Q24 | Improved | Same | Correct identification of Article 52 bis 2 remains, with no additional improvement. |

Other label differences were normalization from `identical` to `same`, with no substantive judgment change.

## 4. Rule activation and answer improvement (26-question benchmark)

The improvement ratio is the number of improved answers divided by the number of questions that triggered the rule. A question may trigger multiple rules.

| Rule | Triggered Before | Triggered After | Improved Before (k/n) | Improved After (k/n) |
|---|---:|---:|---:|---:|
| R1 | 9 | 9 | 5/9 | 5/9 |
| R3 | 3 | 3 | 2/3 | 2/3 |
| R4 | 12 | 12 | 6/12 | 6/12 |
| R6 | 2 | 2 | 2/2 | 1/2 |
| R9 | 1 | 1 | 0/1 | 0/1 |
| R10 | 3 | 3 | 3/3 | 2/3 |
| R11 | 0 | 0 | N/A | N/A |
| R12 | 0 | 0 | N/A | N/A |
| **At least one rule** | **12** | **12** | **6/12** | **6/12** |

R11 and R12 have zero activations in this general benchmark. Their improvement ratios are therefore not applicable; their practical-case activations are reported separately below.

## 5. Judgments by triggered rule

Counts below represent questions in which a rule was triggered. A question can trigger multiple rules, so rows overlap.

| Rule | Before Improved | Before Same | Before Degraded | After Improved | After Same | After Degraded |
|---|---:|---:|---:|---:|---:|---:|
| R1 | 5 | 3 | 1 | 5 | 3 | 1 |
| R3 | 2 | 1 | 0 | 2 | 1 | 0 |
| R4 | 6 | 5 | 1 | 6 | 5 | 1 |
| R6 | 2 | 0 | 0 | 1 | 1 | 0 |
| R9 | 0 | 1 | 0 | 0 | 1 | 0 |
| R10 | 3 | 0 | 0 | 2 | 1 | 0 |

## 6. R11 and R12 practical-case activation

The following counts come from the two practical-case runs (five cases per run). Run1 is not a pre-implementation baseline: both runs were executed after R11 and R12 were implemented.

| Rule | Practical case | Run1 activations | Run2 activations | Judgment Run1 / Run2 |
|---|---:|---:|---:|---|
| R11 | Case 1 | 1 | 1 | yes / yes |
| R12 | Case 3 | 1 | 1 | yes / yes |

- R11 computes overtime pay in code. Case 1: 45 hours per week, 600 DA per hour, and the minimum 50% increase, resulting in 4,500 DA.
- R12 detects the Arabic/French discrepancy in Article 18. Case 3: Arabic version states 6 months, French version states 10 months; the discrepancy is signalled and confidence is reduced.
- Both cases were judged `yes` in Run1 and Run2.
- Full practical-case results are documented in `eval/cas_pratiques_table.md`.

## 7. Interpretation

- The number of benchmark questions triggering at least one rule remained 12/26 in both runs.
- Overall answer judgments changed from 12 improved, 12 same, and 2 degraded to 9 improved, 15 same, and 2 degraded.
- Within the 12 questions that triggered at least one rule, 6 answers were judged improved in both runs.
- Q14, Q16, and Q17 improved.
- Q5 and Q9 require attention because the After answers introduced procedural imprecision or irrelevant content.
- R6 and R10 have one fewer improved judgment each; these changes should be reviewed at question level rather than attributed automatically to a rule.
- R11 and R12 are not triggered by the 26-question general benchmark; their activation and correctness are demonstrated in the practical-case evaluation.
