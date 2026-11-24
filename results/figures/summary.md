# Final run summary

## Test solve rate (51 test problems, std = sample std across seeds)

| model | seeds | valid per seed (/51) | mean | std |
|---|---|---|---|---|
| M0 | 1 | 0 | 0.0% | n/a |
| sft_first_75 | 3 | 3, 3, 3 | 5.9% | 0.0% |
| sft_full | 3 | 2, 2, 2 | 3.9% | 0.0% |
| sft_full_all | 3 | 8, 10, 9 | 17.6% | 2.0% |

![test solve rate](test_solve_rate.png)

## Yield curve (M0, 50 problems from gen_yield_val.jsonl)

| condition | source | problems | samples/problem | ≥1 valid | valid = gold |
|---|---|---|---|---|---|
| none | gen_yield_val.jsonl | 50 | 8 | 4/50 (8%) | 7/7 (100%) |
| first_action | gen_yield_val.jsonl | 50 | 8 | 10/50 (20%) | 27/27 (100%) |
| first_30 | gen_yield_val.jsonl | 50 | 8 | 10/50 (20%) | 34/34 (100%) |
| first_50 | gen_yield_val.jsonl | 50 | 8 | 12/50 (24%) | 37/37 (100%) |
| first_75 | gen_train_val.jsonl | 50 | 8 | 14/50 (28%) | 32/35 (91%) |
| full | gen_train_val.jsonl | 50 | 1 | 50/50 (100%) | 50/50 (100%) |

"valid = gold" counts valid samples (not problems). For hinted conditions the plan includes the hint prefix, so `full` is gold by construction.

![yield curve](yield_curve.png)

## Block-count mix of the 50 yield problems

| blocks | problems |
|---|---|
| 4 | 50 |
