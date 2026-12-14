# N2 - Does FAIR-style saturation generalise beyond SRAF?

Same corpus, same Level-1 outcomes, different instruments. Regenerate with `python3 analysis/instrument_audit.py`.


## Instrument: `sraf`  (n=96 scored, 86 build-attempted)

| dimension | criterion | max | levels observed | mean | sd | varies | if invariant |
|---|---|---:|---|---:|---:|:--:|---|
| Findable | Persistent identifier | 5.00 | partialx94, fullx2 | 2.55 | 0.36 | yes |  |
| Findable | Descriptive metadata | 5.00 | fullx95, absentx1 | 4.95 | 0.51 | yes |  |
| Findable | Landing page | 5.00 | absentx95, fullx1 | 0.05 | 0.51 | yes |  |
| Accessible | Access protocol | 5.62 | fullx96 | 5.62 | 0.00 | **no** | ceiling |
| Accessible | Data licence | 5.62 | absentx95, fullx1 | 0.06 | 0.57 | yes |  |
| Accessible | Access level | 3.75 | absentx95, fullx1 | 0.04 | 0.38 | yes |  |
| Interoperable | Method declared | 6.67 | fullx95, absentx1 | 6.60 | 0.68 | yes |  |
| Interoperable | Workflow language | 6.67 | absentx96 | 0.00 | 0.00 | **no** | floor |
| Interoperable | Related links | 6.67 | absentx95, fullx1 | 0.07 | 0.68 | yes |  |
| Reusable | Software licence | 7.50 | fullx77, absentx15, partialx4 | 6.17 | 2.77 | yes |  |
| Reusable | Commit + versioning | 5.00 | fullx96 | 5.00 | 0.00 | **no** | ceiling |
| Reusable | Community standard | 7.50 | absentx95, fullx1 | 0.08 | 0.77 | yes |  |
| Reproducible | Computational environment (R1) | 12.00 | partialx96 | 6.00 | 0.00 | **no** | mid |
| Reproducible | Methodological transparency (R2) | 9.00 | partialx84, fullx11, absentx1 | 4.97 | 1.53 | yes |  |
| Reproducible | Data provenance (R3) | 9.00 | fullx79, partialx11, absentx6 | 7.92 | 2.51 | yes |  |

- Criteria that vary at all: **11 of 15** (73.3% of criteria).
- Criteria with a minority class of at least 5, so usable in a model: **3** (Software licence, Methodological transparency (R2), Data provenance (R3)).
- Point budget invariant: **29.3 of 100 (29.3%)**.

### Bivariate association with Level-1 outcomes


`resolve_success` (events 48/86)

| criterion | rho | raw p | BH-FDR q | survives 0.05 |
|---|---:|---:|---:|:--:|
| Persistent identifier | -0.018 | 0.8689 | 0.9558 | no |
| Descriptive metadata | +0.122 | 0.2635 | 0.4604 | no |
| Landing page | +0.097 | 0.3767 | 0.4604 | no |
| Data licence | +0.097 | 0.3767 | 0.4604 | no |
| Access level | +0.097 | 0.3767 | 0.4604 | no |
| Method declared | +0.122 | 0.2635 | 0.4604 | no |
| Related links | +0.097 | 0.3767 | 0.4604 | no |
| Software licence | +0.244 | 0.0236 | 0.2599 | no |
| Community standard | +0.097 | 0.3767 | 0.4604 | no |
| Methodological transparency (R2) | +0.157 | 0.1488 | 0.4604 | no |
| Data provenance (R3) | -0.003 | 0.9786 | 0.9786 | no |
| _aggregate (fair_r_v1)_ | +0.199 | 0.0664 | - | - |

`build_success` (events 45/86)

| criterion | rho | raw p | BH-FDR q | survives 0.05 |
|---|---:|---:|---:|:--:|
| Persistent identifier | -0.007 | 0.9477 | 0.9477 | no |
| Descriptive metadata | +0.114 | 0.2975 | 0.4190 | no |
| Landing page | +0.104 | 0.3428 | 0.4190 | no |
| Data licence | +0.104 | 0.3428 | 0.4190 | no |
| Access level | +0.104 | 0.3428 | 0.4190 | no |
| Method declared | +0.114 | 0.2975 | 0.4190 | no |
| Related links | +0.104 | 0.3428 | 0.4190 | no |
| Software licence | +0.209 | 0.0532 | 0.4190 | no |
| Community standard | +0.104 | 0.3428 | 0.4190 | no |
| Methodological transparency (R2) | +0.113 | 0.2995 | 0.4190 | no |
| Data provenance (R3) | -0.034 | 0.7587 | 0.8346 | no |
| _aggregate (fair_r_v1)_ | +0.144 | 0.1849 | - | - |

### Firth penalized logistic regression


`resolve_success` (events 48/86, 3 predictors, EPV=16.0)

| predictor (standardised) | coef | odds ratio | penalized LR p | BH-FDR q |
|---|---:|---:|---:|---:|
| Software licence | +0.459 | 1.58 | 0.0064 | 0.0191 |
| Methodological transparency (R2) | +0.260 | 1.30 | 0.0413 | 0.0619 |
| Data provenance (R3) | -0.039 | 0.96 | 0.0853 | 0.0853 |

`build_success` (events 45/86, 3 predictors, EPV=15.0)

| predictor (standardised) | coef | odds ratio | penalized LR p | BH-FDR q |
|---|---:|---:|---:|---:|
| Software licence | +0.406 | 1.50 | 0.0109 | 0.0326 |
| Methodological transparency (R2) | +0.180 | 1.20 | 0.0575 | 0.0801 |
| Data provenance (R3) | -0.074 | 0.93 | 0.0801 | 0.0801 |

### Cross-validated discrimination (10-fold, 20 repeats)

| outcome | model | CV AUC (mean +/- sd) |
|---|---|---:|
| `resolve_success` | aggregate score | 0.607 +/- 0.183 |
| `resolve_success` | Software licence only | 0.595 +/- 0.136 |
| `resolve_success` | re-weighted, in-fold | 0.618 +/- 0.180 |
| `build_success` | aggregate score | 0.580 +/- 0.182 |
| `build_success` | Software licence only | 0.582 +/- 0.132 |
| `build_success` | re-weighted, in-fold | 0.587 +/- 0.182 |

## Instrument: `howfairis`  (n=96 scored, 86 build-attempted)

| dimension | criterion | max | levels observed | mean | sd | varies | if invariant |
|---|---|---:|---|---:|---:|:--:|---|
| fair-software.eu | Public repository | - | passx96 | 1.00 | 0.00 | **no** | structural |
| fair-software.eu | Software licence | - | passx82, failx14 | 0.85 | 0.35 | yes |  |
| fair-software.eu | Package registry | - | failx81, passx15 | 0.16 | 0.36 | yes |  |
| fair-software.eu | Citation metadata | - | failx84, passx12 | 0.12 | 0.33 | yes |  |
| fair-software.eu | Quality checklist | - | failx96 | 0.00 | 0.00 | **no** | floor |

- Criteria that vary at all: **3 of 5** (60.0% of criteria).
- Criteria with a minority class of at least 5, so usable in a model: **3** (Software licence, Package registry, Citation metadata).
- Unweighted instrument, so there is no point budget to report. Compare the criterion proportion above.

### Bivariate association with Level-1 outcomes


`resolve_success` (events 48/86)

| criterion | rho | raw p | BH-FDR q | survives 0.05 |
|---|---:|---:|---:|:--:|
| Software licence | +0.220 | 0.0417 | 0.1252 | no |
| Package registry | +0.100 | 0.3575 | 0.4204 | no |
| Citation metadata | +0.088 | 0.4204 | 0.4204 | no |
| _aggregate (howfairis_total)_ | +0.222 | 0.0404 | - | - |

`build_success` (events 45/86)

| criterion | rho | raw p | BH-FDR q | survives 0.05 |
|---|---:|---:|---:|:--:|
| Software licence | +0.192 | 0.0764 | 0.2292 | no |
| Package registry | +0.132 | 0.2258 | 0.2891 | no |
| Citation metadata | +0.116 | 0.2891 | 0.2891 | no |
| _aggregate (howfairis_total)_ | +0.235 | 0.0294 | - | - |

### Firth penalized logistic regression


`resolve_success` (events 48/86, 3 predictors, EPV=16.0)

| predictor (standardised) | coef | odds ratio | penalized LR p | BH-FDR q |
|---|---:|---:|---:|---:|
| Software licence | +0.401 | 1.49 | 0.0118 | 0.0353 |
| Package registry | +0.089 | 1.09 | 0.0867 | 0.0909 |
| Citation metadata | +0.061 | 1.06 | 0.0909 | 0.0909 |

`build_success` (events 45/86, 3 predictors, EPV=15.0)

| predictor (standardised) | coef | odds ratio | penalized LR p | BH-FDR q |
|---|---:|---:|---:|---:|
| Software licence | +0.331 | 1.39 | 0.0216 | 0.0649 |
| Package registry | +0.148 | 1.16 | 0.0736 | 0.0834 |
| Citation metadata | +0.103 | 1.11 | 0.0834 | 0.0834 |

### Cross-validated discrimination (10-fold, 20 repeats)

| outcome | model | CV AUC (mean +/- sd) |
|---|---|---:|
| `resolve_success` | aggregate score | 0.611 +/- 0.165 |
| `resolve_success` | Software licence only | 0.573 +/- 0.118 |
| `resolve_success` | re-weighted, in-fold | 0.607 +/- 0.166 |
| `build_success` | aggregate score | 0.619 +/- 0.165 |
| `build_success` | Software licence only | 0.565 +/- 0.122 |
| `build_success` | re-weighted, in-fold | 0.615 +/- 0.167 |

## Cross-instrument summary

| instrument | n | criteria | varying | usable | invariant criteria | invariant points |
|---|---:|---:|---:|---:|---:|---:|
| sraf | 96 | 15 | 11 | 3 | 26.7% | 29.3% |
| howfairis | 96 | 5 | 3 | 3 | 40.0% | n/a (unweighted) |

Read the last two columns together. The criterion proportion is the comparable figure; the point proportion exists only where the instrument defines a budget.

Before concluding that an instrument saturates, check the *if invariant* column in its own table above. Ceiling invariance across several instruments supports the N1 claim. Floor invariance usually means the instrument was never designed for executable research artifacts, which is a finding about scope rather than about the literature, and structural invariance is an artifact of how this corpus was sampled.
