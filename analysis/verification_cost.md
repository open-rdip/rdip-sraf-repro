# N7. Selective verification cost model

86 attempted studies, 7.18h of verification wall-clock. Regenerate with `python3 analysis/verification_cost.py`.

## Why the cost structure caps triage

| outcome | n success | n fail | compute on successes | compute on failures | median cost success | median cost failure |
|---|---:|---:|---:|---:|---:|---:|
| `resolve` | 48 | 38 | 5.82h (81.2%) | 1.35h (18.8%) | 352s | 49s |
| `build` | 45 | 41 | 5.40h (75.3%) | 1.78h (24.7%) | 352s | 57s |

The compute on failures is the **entire budget a perfect oracle could save**. A predictor saves some fraction of that, never more.

## Triage curves, `resolve`

Rank studies by a predictor, attempt in that order, stop at a compute budget. Coverage is the fraction of all successes captured. Random is the mean over 2000 permutations; oracle attempts successes cheapest-first and is the best any ranking can do.

| ranking | AUC | coverage @25% | @50% | @75% | budget for 80% | for 90% |
|---|---:|---:|---:|---:|---:|---:|
| oracle | 0.762 | 60.5% | 84.3% | 98.3% | 46.0% | 61.7% |
| fair_r | 0.525 | 25.0% | 60.6% | 73.3% | 84.1% | 92.0% |
| sraf_licence | 0.634 | 48.9% | 66.1% | 83.7% | 70.6% | 89.9% |
| howfairis | 0.608 | 31.2% | 72.8% | 86.0% | 68.5% | 85.4% |
| hf_licence | 0.654 | 51.1% | 68.8% | 86.1% | 67.3% | 85.4% |
| cheapest first | 0.666 | 50.7% | 72.9% | 88.5% | 64.9% | 80.5% |
| _random (mean of 2000)_ | 0.502 | 25.5% | 50.2% | 75.0% | - | - |

## Triage curves, `build`

Rank studies by a predictor, attempt in that order, stop at a compute budget. Coverage is the fraction of all successes captured. Random is the mean over 2000 permutations; oracle attempts successes cheapest-first and is the best any ranking can do.

| ranking | AUC | coverage @25% | @50% | @75% | budget for 80% | for 90% |
|---|---:|---:|---:|---:|---:|---:|
| oracle | 0.781 | 63.3% | 87.2% | 99.9% | 41.1% | 55.8% |
| fair_r | 0.512 | 24.4% | 58.0% | 71.5% | 84.1% | 92.0% |
| sraf_licence | 0.633 | 49.9% | 66.0% | 82.6% | 67.0% | 89.9% |
| howfairis | 0.616 | 33.3% | 73.3% | 87.3% | 65.9% | 85.4% |
| hf_licence | 0.656 | 52.3% | 68.9% | 86.7% | 64.5% | 85.4% |
| cheapest first | 0.671 | 51.9% | 73.3% | 90.0% | 62.2% | 76.8% |
| _random (mean of 2000)_ | 0.500 | 25.3% | 50.0% | 74.6% | - | - |

