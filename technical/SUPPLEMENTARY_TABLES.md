# Electronic supplementary tables and figure

Companion to *Mathematical Decision Certification for PV Inverter Monitoring with Incomplete Telemetry*. Eleven secondary author-generated tables and one figure retain their original IDs, values and definitions. They do not contain raw measurements. The condensed supplement retains 25 tables and the other two supplementary figures. See the [formatted PDF](SUPPLEMENTARY_TABLES.pdf), [exact LaTeX source](SUPPLEMENTARY_TABLES.tex), [extended methods](EXTENDED_SUPPLEMENTARY_NOTES.md) and [application](https://shaikhamalkawi-ux.github.io/pv-inverter-decision-certification/). Source: [OEDI PVDAQ, DOI 10.25984/1846021](https://doi.org/10.25984/1846021), CC BY 4.0. Retrospective, dependent evaluations are not field validation. No third-party data or additional code redistribution rights are asserted.

## Table S2

Equal-cost raw/sigmoid/calibration-threshold current-only models in 9068. Historical and late peer/meter errors and late recalls are percentages. All score transformations/thresholds fitted or selected from 2020 only.

| Model | Rule | Historical peer error (%) | Historical meter error (%) | Late peer error (%) | Late meter error (%) | Late peer recall (%) | Late meter recall (%) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| HGB | Raw | 14.50 | 10.85 | 35.92 | 58.71 | 5.83 | 81.16 |
| HGB | Sigmoid | 14.49 | 10.98 | 32.57 | 56.47 | 0.00 | 78.72 |
| HGB | Min. cal. loss | 14.13 | 11.14 | 33.77 | 56.93 | 2.07 | 72.07 |
| Logistic | Raw | 14.49 | 11.35 | 32.56 | 59.18 | 0.00 | 85.82 |
| Logistic | Sigmoid | 14.49 | 10.98 | 32.56 | 57.93 | 0.00 | 86.47 |
| Logistic | Min. cal. loss | 14.49 | 10.85 | 32.56 | 59.46 | 0.00 | 86.41 |
| Tree | Raw | 14.07 | 11.75 | 35.83 | 57.33 | 5.42 | 80.11 |
| Tree | Sigmoid | 14.29 | 12.51 | 33.56 | 25.41 | 2.58 | 73.41 |
| Tree | Min. cal. loss | 14.09 | 11.78 | 34.18 | 57.27 | 0.39 | 80.07 |

## Table S3

Equal-cost exact-15-min historical information comparison on the separate recorded decision cohorts. HGB peer/meter and persistence loss in percent, difference meter minus peer in pp. This table is not an outage experiment.

| Setting | N | History peer | History meter | Persistence | Δ (pp) |
| --- | --- | --- | --- | --- | --- |
| 9068 historical | 215,731 | 13.053 | 8.974 | 10.249 | -4.079 |
| 9068 extension | 95,013 | 31.945 | 56.028 | 13.932 | +24.083 |
| 9069 channel transfer | 632,325 | 11.735 | 11.715 | 14.967 | -0.020 |
| 9069 within channel | 123,109 | 12.653 | 12.573 | 15.246 | -0.080 |
| 7333 pooled blocks | 2,924,361 | 9.242 | 9.418 | 8.695 | +0.176 |
| 2107 backward | 38,076 | 11.939 | 11.713 | 9.263 | -0.226 |
| 2107 exact | 37,716 | 12.599 | 12.528 | 9.898 | -0.072 |

## Table S9

Group-level budget-one guard comparison in the holdout 24-h windows. Base is the number of segments detected by persistence; P and M are increments from peer and meter scores. Unknown additions are counted explicitly.

| Scenario | Group | Segments | Base | P new | P FP | P unk. | M new | M FP | M unk. |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 9068 full | 0 | 3,296 | 1,759 | 23 | 50 | 0 | 43 | 211 | 1 |
| 7333 full | 1 | 374 | 186 | 21 | 42 | 17 | 21 | 48 | 16 |
| 7333 full | 2 | 2,210 | 835 | 60 | 48 | 0 | 59 | 57 | 0 |
| 7333 full | 3 | 2,761 | 797 | 67 | 113 | 5 | 58 | 91 | 5 |
| 7333 full | 4 | 2,173 | 503 | 72 | 113 | 0 | 58 | 107 | 0 |
| 7333 full | 5 | 3,714 | 853 | 86 | 105 | 0 | 88 | 106 | 0 |
| 7333 full | 6 | 3,101 | 662 | 75 | 74 | 2 | 63 | 77 | 2 |
| 7333 half | 1 | 374 | 186 | 17 | 32 | 377 | 15 | 16 | 351 |
| 7333 half | 2 | 2,210 | 828 | 57 | 35 | 20 | 49 | 50 | 20 |
| 7333 half | 3 | 2,761 | 788 | 54 | 88 | 12 | 45 | 130 | 23 |
| 7333 half | 4 | 2,173 | 503 | 35 | 42 | 2 | 37 | 51 | 4 |
| 7333 half | 5 | 3,714 | 849 | 64 | 89 | 9 | 70 | 97 | 7 |
| 7333 half | 6 | 3,101 | 656 | 51 | 47 | 0 | 45 | 53 | 0 |

## Table S10

Verification scope for the contiguous replay and allocation follow-on. Counts refer to deterministic computational checks, not independent statistical experiments.

| Object | Verification |
| --- | --- |
| Contiguous replay | 3,230 result rows, 84,262 integer/other comparisons, 68,186,880 prefix or action-invariant checks; zero detected violations. Exact full/half truth, clock and history agreement. |
| Allocation follow-on | 27,274,752 inherited guard action cells match; 109,099,008 prefix/action cells and 324,480 prefix-truncation/future-score comparison cells; zero detected violations. |
| Allocation count and choice | 2,890 rows cross-checked by two counters (75,140 integer fields); 5,512 calibration rows, 104 selected cells, 22,048 cap comparisons; regenerated selected decisions on 54,549,504 cells; 81,324 readback table/selection comparisons. |
| Workload attribution | 23,676 episode rows, 135 group-policy-period rows, 35 pooled rows; 13,637,460 support/action-cell and integer-count checks; zero detected violations. Exact rational expectations and calibration-only hash policy. |
| Independent training repeat | Not performed for all six contiguous-replay fits; the allocation replay uses frozen traces and performs no refit. |
| Deployment and data release | No field trial, approved workload cost, actual fault label, recovery-time evidence, or permanent public repository DOI. Public permissions and author declarations remain to be confirmed. |

## Table S11

Known-onset sensitivity: only observed low segments preceded by a scored normal slot in the same outage. All policies use the same evaluated truth in each scenario. P and M denote the one-token peer and meter guards.

| Scenario | Min. (min) | Segments | Base | P | M |
| --- | --- | --- | --- | --- | --- |
| 9068 (late) | 30 | 414 | 289 | 295 | 293 |
|  | 60 | 188 | 138 | 142 | 140 |
| 7333 (full) | 30 | 871 | 378 | 428 | 412 |
|  | 60 | 299 | 152 | 173 | 167 |
| 7333 (half) | 30 | 871 | 378 | 403 | 400 |
|  | 60 | 299 | 152 | 168 | 161 |
| 9069 (2023) | 30 | 47 | 14 | 14 | 15 |
|  | 60 | 16 | 4 | 4 | 4 |

## Table S12

Budget-one engineering and duration-score comparisons in holdout 24-h windows. All extra slots are charged; FP and unknown additions are separate. Long means observed segments at least 60 min. Saved time is the reduction of restricted undetected minutes for long segments, not recovered generation.

| Scenario | Proposal | Added | FP+ | Unk.+ | New | Long new | Saved min |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 9068 (late) | Score | 73 | 50 | 0 | 23 | 9 | 260 |
|  | Engineering | 10 | 7 | 0 | 3 | 1 | 10 |
|  | Duration score | 62 | 47 | 0 | 15 | 6 | 195 |
| 7333 (full) | Score | 900 | 495 | 24 | 381 | 93 | 6870 |
|  | Engineering | 394 | 309 | 1 | 84 | 9 | 1010 |
|  | Duration score | 798 | 436 | 21 | 341 | 99 | 7015 |
| 7333 (half) | Score | 1031 | 333 | 420 | 278 | 80 | 5375 |
|  | Engineering | 291 | 208 | 23 | 60 | 6 | 610 |
|  | Duration score | 1012 | 321 | 416 | 275 | 80 | 5325 |
| 9069 (2023) | Score | 220 | 76 | 0 | 144 | 49 | 3760 |
|  | Engineering | 105 | 77 | 0 | 28 | 10 | 815 |
|  | Duration score | 185 | 53 | 0 | 132 | 54 | 4190 |

## Table S14

Illustrative history-freshness restriction at outage start, B=1, 24-h holdout. None denotes the unchanged primary guard. A finite history age limit also requires an observed eligible pre-outage history. The original additional alerts are suppressed, not reallocated. Unknown fraction uses all issued extra slots as denominator.

| Scenario | Prior limit (h) | Added | New | FP+ | Unk.+ | Unk. (%) |
| --- | --- | --- | --- | --- | --- | --- |
| 9068 (late) | None | 73 | 23 | 50 | 0 | 0.00 |
|  | 24 | 67 | 21 | 46 | 0 | 0.00 |
|  | 72 | 73 | 23 | 50 | 0 | 0.00 |
|  | 168 | 73 | 23 | 50 | 0 | 0.00 |
| 7333 (full) | None | 900 | 381 | 495 | 24 | 2.67 |
|  | 24 | 866 | 379 | 485 | 2 | 0.23 |
|  | 72 | 872 | 380 | 488 | 4 | 0.46 |
|  | 168 | 873 | 381 | 488 | 4 | 0.46 |
| 7333 (half) | None | 1031 | 278 | 333 | 420 | 40.74 |
|  | 24 | 635 | 275 | 328 | 32 | 5.04 |
|  | 72 | 651 | 277 | 333 | 41 | 6.30 |
|  | 168 | 660 | 278 | 333 | 49 | 7.42 |
| 9069 (2023) | None | 220 | 144 | 76 | 0 | 0.00 |
|  | 24 | 206 | 137 | 69 | 0 | 0.00 |
|  | 72 | 220 | 144 | 76 | 0 | 0.00 |
|  | 168 | 220 | 144 | 76 | 0 | 0.00 |

## Table S25

Selected-policy changes relative to unresolved-first. U = unchanged baseline; T0 = optimistic tie-break among maximum-unresolved groups. Gains are signed known-reference certificate counts; pp are percentage-point changes in coverage. Worse columns count clocks with fewer certificates than the reference. All workloads match exactly within each cap/year/response scenario.

| Year | Cap | Fail | Policy | Count gain Low | Count gain All | Coverage gain Low (pp) | Coverage gain All (pp) | Worse clocks Low | Worse clocks All |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2022 | 3 | 0 | U | +0 | +0 | +0.000 | +0.000 | 0 | 0 |
| 2022 | 3 | 1 | U | +0 | +0 | +0.000 | +0.000 | 0 | 0 |
| 2022 | 6 | 0 | T0 | +122 | +79 | +1.284 | +0.059 | 3 | 35 |
| 2022 | 6 | 1 | T0 | +123 | +57 | +1.294 | +0.043 | 3 | 38 |
| 2022 | 12 | 0 | T0 | +255 | +31 | +2.683 | +0.023 | 6 | 103 |
| 2022 | 12 | 1 | T0 | +269 | +27 | +2.830 | +0.020 | 4 | 96 |
| 2022 | 18 | 0 | T0 | +289 | +59 | +3.041 | +0.044 | 9 | 130 |
| 2022 | 18 | 1 | T0 | +253 | +25 | +2.662 | +0.019 | 10 | 145 |
| 2023 | 3 | 0 | U | +0 | +0 | +0.000 | +0.000 | 0 | 0 |
| 2023 | 3 | 1 | U | +0 | +0 | +0.000 | +0.000 | 0 | 0 |
| 2023 | 6 | 0 | T0 | +114 | +78 | +1.320 | +0.075 | 4 | 41 |
| 2023 | 6 | 1 | T0 | +97 | +102 | +1.123 | +0.098 | 6 | 33 |
| 2023 | 12 | 0 | T0 | +285 | +116 | +3.299 | +0.111 | 8 | 99 |
| 2023 | 12 | 1 | T0 | +254 | +79 | +2.940 | +0.076 | 8 | 86 |
| 2023 | 18 | 0 | T0 | +353 | +171 | +4.086 | +0.164 | 14 | 93 |
| 2023 | 18 | 1 | T0 | +329 | +177 | +3.808 | +0.170 | 7 | 83 |

## Table S27

Transfer ledger, 4 groups of 5, fixed seed zero. Each policy cell reports Low/All known-reference certificate counts. RR = rotating round robin; U = unresolved-first; O = optimistic low priority; T0 = zero-tolerance tie-break. Bound = exact fixed-order offline Low frontier. Worse = paired clocks with lower Low/All under T0 versus U. Cap 3 T0 is diagnostic only. Attempts match across all policies.

| Year | Cap | Fail | Attempts | RR | U | O | T0 | Bound | Worse |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2022 | 3 | 0 | 9,210 | 439/650 | 454/662 | 1,294/2,267 | 1,294/2,274 | 1,854 | 0/40 |
| 2022 | 3 | 1 | 9,210 | 238/238 | 249/249 | 359/359 | 359/359 | 476 | 1/1 |
| 2022 | 6 | 0 | 18,030 | 1,641/11,224 | 1,668/11,321 | 2,305/10,961 | 2,304/11,036 | 2,577 | 3/384 |
| 2022 | 6 | 1 | 18,030 | 448/448 | 456/456 | 511/511 | 511/511 | 522 | 0/0 |
| 2023 | 3 | 0 | 7,251 | 2,469/3,538 | 2,531/3,591 | 3,042/4,033 | 3,042/4,077 | 3,481 | 0/38 |
| 2023 | 3 | 1 | 7,251 | 1,355/1,355 | 1,417/1,417 | 1,872/1,872 | 1,873/1,873 | 2,479 | 0/0 |
| 2023 | 6 | 0 | 12,734 | 3,656/10,517 | 3,758/10,816 | 3,836/10,523 | 3,836/10,774 | 3,841 | 0/54 |
| 2023 | 6 | 1 | 12,734 | 2,594/2,594 | 2,633/2,633 | 2,817/2,817 | 2,817/2,817 | 2,829 | 0/0 |

## Table S28

Transfer ledger, 2 groups of 10, fixed seed zero. Each policy cell reports Low/All known-reference certificate counts. RR = rotating round robin; U = unresolved-first; O = optimistic low priority; T0 = zero-tolerance tie-break. Bound = exact fixed-order offline Low frontier. Worse = paired clocks with lower Low/All under T0 versus U. Cap 3 T0 is diagnostic only. Attempts match across all policies.

| Year | Cap | Fail | Attempts | RR | U | O | T0 | Bound | Worse |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2022 | 3 | 0 | 8,610 | 1,807/20,937 | 1,947/21,867 | 2,386/20,073 | 2,071/21,760 | 2,629 | 4/59 |
| 2022 | 3 | 1 | 8,610 | 1,388/17,297 | 1,492/19,194 | 1,902/16,667 | 1,617/19,053 | 2,150 | 4/80 |
| 2022 | 6 | 0 | 17,220 | 3,043/25,008 | 3,566/26,120 | 3,676/25,490 | 3,636/26,140 | 3,783 | 7/32 |
| 2022 | 6 | 1 | 17,220 | 2,451/23,488 | 2,790/24,310 | 2,916/23,791 | 2,853/24,332 | 3,036 | 1/21 |
| 2023 | 3 | 0 | 5,262 | 523/6,438 | 440/5,881 | 1,266/3,986 | 1,139/3,657 | 1,586 | 39/693 |
| 2023 | 3 | 1 | 5,262 | 403/5,162 | 364/4,849 | 839/3,321 | 761/3,104 | 1,123 | 33/539 |
| 2023 | 6 | 0 | 10,524 | 1,865/8,873 | 3,750/12,374 | 3,775/10,785 | 3,785/12,405 | 3,864 | 0/2 |
| 2023 | 6 | 1 | 10,524 | 1,273/7,762 | 2,714/9,316 | 2,827/8,975 | 2,820/9,361 | 2,941 | 1/16 |

## Table S31

Failed-read stress under dispersed floor-half masks, 2023. All available attempts are allowed; a policy stops early if every initially measured target is certified. 7333 ends in October and uses the inherited cohort; 9069 is restricted to the evaluator-only active stratum. Coverage (all), low and group resolution are percentages with their distinct denominators. Saved denotes reduction in attempted reads relative to attempting every hidden channel under the same response pattern.

| Site | Nonresponses | Attempts | Full | Saved (%) | All (%) | Low (%) | Group (%) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 7333 | 0 | 35,561 | 96,084 | 62.99 | 100.00 | 100.00 | 100.00 |
| 7333 | 1 | 38,765 | 96,084 | 59.66 | 98.53 | 92.99 | 90.43 |
| 7333 | 2 | 41,798 | 96,084 | 56.50 | 97.07 | 85.98 | 83.59 |
| 9069 | 0 | 2,516 | 4,068 | 38.15 | 100.00 | 100.00 | 100.00 |
| 9069 | 1 | 3,413 | 4,068 | 16.10 | 89.56 | 70.52 | 76.20 |
| 9069 | 2 | 4,068 | 4,068 | 0.00 | 1.75 | 13.60 | 0.00 |

## Figure S3

Paired temporal sensitivity from Tables~S35–S36: point estimates and descriptive 2.5th–97.5th percentiles of 5,000 paired 14-calendar-day block resamples. (a) Gain in detection of observed relative-low segments lasting at least 60 min, in percentage points. (b) Percentage of reference attempts avoided in the three focal native-response (R0) comparisons. The 7333 layouts reuse segment identities and the 2107 layouts reuse one site. The ranges describe within-record sensitivity, not independent-site confidence intervals. The other block lengths remain in the archived intervals; focal readback sensitivity is reported in Table~S36.

[Original vector figure (PDF)](temporal_sensitivity.pdf) — also included in the formatted appendix PDF.
