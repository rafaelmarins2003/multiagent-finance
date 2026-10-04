# Main experiment: generated numerical supplement

Generated from the original frozen report and audited descriptive diagnostics. Every rate keeps the planned denominator. Token medians use only items with complete usage; unknown totals are not zero. DS denotes DeepSeek.

| Condition | Exact /456 | Exact % | Without citations % | OK | Error | Not run | Calls | Median output tokens (known items) | Unknown token items | Total output tokens | Observed output tokens (lower bound) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| r0.k1.notes.deepseek-v4.1-flash | 456 | 100.00 | 100.00 | 456 | 0 | 0 | 0 | 0.0 | 0 | 0 | 0 |
| b1.k1.notes.deepseek-v4.1-flash | 405 | 88.82 | 93.64 | 456 | 0 | 0 | 462 | 3,782.5 | 0 | 2166937 | 2166937 |
| b2.k2.notes.deepseek-v4.1-flash | 405 | 88.82 | 94.74 | 456 | 0 | 0 | 922 | 8,089.0 | 1 | unknown | 4273615 |
| b2.k3.notes.deepseek-v4.1-flash | 397 | 87.06 | 93.42 | 456 | 0 | 0 | 1380 | 13,111.0 | 1 | unknown | 6575866 |
| x1.k1.notes.deepseek-v4.1-flash | 414 | 90.79 | 94.52 | 452 | 4 | 0 | 1026 | 6,578.0 | 1 | unknown | 4323213 |
| b3h.k1.notes.deepseek-v4.1-flash | 424 | 92.98 | 92.98 | 456 | 0 | 0 | 1781 | 7,926.0 | 2 | unknown | 3766272 |
| b4h.k1.notes.deepseek-v4.1-flash | 419 | 91.89 | 91.89 | 455 | 1 | 0 | 3155 | 9,986.0 | 1 | unknown | 5263605 |
| b1.k1.structured.deepseek-v4.1-flash | 417 | 91.45 | 96.93 | 456 | 0 | 0 | 457 | 3,156.5 | 0 | 1706338 | 1706338 |
| b3h.k1.structured.deepseek-v4.1-flash | 447 | 98.03 | 98.03 | 456 | 0 | 0 | 1787 | 7,116.0 | 1 | unknown | 3514726 |
| b1.k1.notes.glm-5.3-flash | 412 | 90.35 | 93.20 | 456 | 0 | 0 | 474 | 4,366.5 | 2 | unknown | 2530151 |
| b3h.k1.notes.glm-5.3-flash | 387 | 84.87 | 86.62 | 415 | 1 | 40 | 1630 | 8,598.5 | 2 | unknown | 3862451 |

## Check errors

Counts overlap; execution omissions are not model abstentions.

| Condition | Checks | Reference violations | False violations | Missed violations | Missed from execution omission | Unwarranted | Unnecessary abstention | Incomplete support | Observation errors | Observations omitted |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| r0.k1.notes.deepseek-v4.1-flash | 3432 | 534 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| b1.k1.notes.deepseek-v4.1-flash | 3432 | 534 | 1 | 0 | 0 | 1 | 9 | 24 | 13 | 22 |
| b2.k2.notes.deepseek-v4.1-flash | 3432 | 534 | 0 | 0 | 0 | 1 | 5 | 29 | 15 | 9 |
| b2.k3.notes.deepseek-v4.1-flash | 3432 | 534 | 0 | 2 | 0 | 0 | 9 | 30 | 16 | 12 |
| x1.k1.notes.deepseek-v4.1-flash | 3432 | 534 | 0 | 10 | 10 | 0 | 4 | 17 | 13 | 8 |
| b3h.k1.notes.deepseek-v4.1-flash | 3432 | 534 | 1 | 0 | 0 | 1 | 8 | 0 | 26 | 17 |
| b4h.k1.notes.deepseek-v4.1-flash | 3432 | 534 | 9 | 6 | 5 | 9 | 16 | 0 | 23 | 23 |
| b1.k1.structured.deepseek-v4.1-flash | 3432 | 534 | 0 | 1 | 0 | 0 | 1 | 26 | 12 | 3 |
| b3h.k1.structured.deepseek-v4.1-flash | 3432 | 534 | 0 | 8 | 0 | 0 | 9 | 0 | 0 | 5 |
| b1.k1.notes.glm-5.3-flash | 3432 | 534 | 8 | 1 | 0 | 9 | 5 | 20 | 4 | 31 |
| b3h.k1.notes.glm-5.3-flash | 3432 | 534 | 9 | 42 | 42 | 9 | 4 | 7 | 4 | 4 |

## Per-gate passes (out of 456)

| Condition | Valid | States | Citations | Gaps | Observations | Summary |
| --- | --- | --- | --- | --- | --- | --- |
| r0.k1.notes.deepseek-v4.1-flash | 456 | 456 | 456 | 456 | 456 | 456 |
| b1.k1.notes.deepseek-v4.1-flash | 452 | 445 | 428 | 435 | 443 | 445 |
| b2.k2.notes.deepseek-v4.1-flash | 450 | 445 | 421 | 439 | 441 | 445 |
| b2.k3.notes.deepseek-v4.1-flash | 453 | 448 | 423 | 439 | 440 | 448 |
| x1.k1.notes.deepseek-v4.1-flash | 451 | 447 | 434 | 443 | 439 | 447 |
| b3h.k1.notes.deepseek-v4.1-flash | 456 | 450 | 456 | 450 | 430 | 450 |
| b4h.k1.notes.deepseek-v4.1-flash | 454 | 437 | 454 | 436 | 432 | 437 |
| b1.k1.structured.deepseek-v4.1-flash | 451 | 450 | 425 | 448 | 445 | 450 |
| b3h.k1.structured.deepseek-v4.1-flash | 456 | 447 | 456 | 447 | 456 | 447 |
| b1.k1.notes.glm-5.3-flash | 453 | 441 | 439 | 428 | 449 | 441 |
| b3h.k1.notes.glm-5.3-flash | 414 | 403 | 405 | 398 | 411 | 403 |

## Reference-undetermined case slice

Includes every planned item of cases with at least one undetermined reference check.

| Condition | Planned items | Exact | Exact % |
| --- | --- | --- | --- |
| r0.k1.notes.deepseek-v4.1-flash | 339 | 339 | 100.00 |
| b1.k1.notes.deepseek-v4.1-flash | 339 | 300 | 88.50 |
| b2.k2.notes.deepseek-v4.1-flash | 339 | 303 | 89.38 |
| b2.k3.notes.deepseek-v4.1-flash | 339 | 297 | 87.61 |
| x1.k1.notes.deepseek-v4.1-flash | 339 | 308 | 90.86 |
| b3h.k1.notes.deepseek-v4.1-flash | 339 | 322 | 94.99 |
| b4h.k1.notes.deepseek-v4.1-flash | 339 | 312 | 92.04 |
| b1.k1.structured.deepseek-v4.1-flash | 339 | 310 | 91.45 |
| b3h.k1.structured.deepseek-v4.1-flash | 339 | 335 | 98.82 |
| b1.k1.notes.glm-5.3-flash | 339 | 306 | 90.27 |
| b3h.k1.notes.glm-5.3-flash | 339 | 282 | 83.19 |

## State confusion (columns are predicted states)

| Condition | Reference state | Met | Violated | Undetermined | Not applicable | Missing |
| --- | --- | --- | --- | --- | --- | --- |
| r0.k1.notes.deepseek-v4.1-flash | met | 2376 | 0 | 0 | 0 | 0 |
| r0.k1.notes.deepseek-v4.1-flash | violated | 0 | 534 | 0 | 0 | 0 |
| r0.k1.notes.deepseek-v4.1-flash | undetermined | 0 | 0 | 474 | 0 | 0 |
| r0.k1.notes.deepseek-v4.1-flash | not_applicable | 0 | 0 | 0 | 48 | 0 |
| b1.k1.notes.deepseek-v4.1-flash | met | 2367 | 0 | 9 | 0 | 0 |
| b1.k1.notes.deepseek-v4.1-flash | violated | 0 | 534 | 0 | 0 | 0 |
| b1.k1.notes.deepseek-v4.1-flash | undetermined | 0 | 1 | 473 | 0 | 0 |
| b1.k1.notes.deepseek-v4.1-flash | not_applicable | 0 | 0 | 0 | 48 | 0 |
| b2.k2.notes.deepseek-v4.1-flash | met | 2371 | 0 | 5 | 0 | 0 |
| b2.k2.notes.deepseek-v4.1-flash | violated | 0 | 534 | 0 | 0 | 0 |
| b2.k2.notes.deepseek-v4.1-flash | undetermined | 1 | 0 | 473 | 0 | 0 |
| b2.k2.notes.deepseek-v4.1-flash | not_applicable | 0 | 0 | 0 | 48 | 0 |
| b2.k3.notes.deepseek-v4.1-flash | met | 2369 | 0 | 7 | 0 | 0 |
| b2.k3.notes.deepseek-v4.1-flash | violated | 0 | 532 | 2 | 0 | 0 |
| b2.k3.notes.deepseek-v4.1-flash | undetermined | 0 | 0 | 474 | 0 | 0 |
| b2.k3.notes.deepseek-v4.1-flash | not_applicable | 0 | 0 | 0 | 48 | 0 |
| x1.k1.notes.deepseek-v4.1-flash | met | 2354 | 0 | 4 | 0 | 18 |
| x1.k1.notes.deepseek-v4.1-flash | violated | 0 | 524 | 0 | 0 | 10 |
| x1.k1.notes.deepseek-v4.1-flash | undetermined | 0 | 0 | 467 | 0 | 7 |
| x1.k1.notes.deepseek-v4.1-flash | not_applicable | 0 | 0 | 0 | 48 | 0 |
| b3h.k1.notes.deepseek-v4.1-flash | met | 2368 | 0 | 8 | 0 | 0 |
| b3h.k1.notes.deepseek-v4.1-flash | violated | 0 | 534 | 0 | 0 | 0 |
| b3h.k1.notes.deepseek-v4.1-flash | undetermined | 0 | 1 | 473 | 0 | 0 |
| b3h.k1.notes.deepseek-v4.1-flash | not_applicable | 0 | 0 | 0 | 48 | 0 |
| b4h.k1.notes.deepseek-v4.1-flash | met | 2358 | 0 | 15 | 0 | 3 |
| b4h.k1.notes.deepseek-v4.1-flash | violated | 0 | 528 | 1 | 0 | 5 |
| b4h.k1.notes.deepseek-v4.1-flash | undetermined | 0 | 9 | 464 | 0 | 1 |
| b4h.k1.notes.deepseek-v4.1-flash | not_applicable | 0 | 0 | 0 | 48 | 0 |
| b1.k1.structured.deepseek-v4.1-flash | met | 2376 | 0 | 0 | 0 | 0 |
| b1.k1.structured.deepseek-v4.1-flash | violated | 0 | 533 | 1 | 0 | 0 |
| b1.k1.structured.deepseek-v4.1-flash | undetermined | 0 | 0 | 474 | 0 | 0 |
| b1.k1.structured.deepseek-v4.1-flash | not_applicable | 0 | 0 | 0 | 48 | 0 |
| b3h.k1.structured.deepseek-v4.1-flash | met | 2375 | 0 | 1 | 0 | 0 |
| b3h.k1.structured.deepseek-v4.1-flash | violated | 0 | 526 | 8 | 0 | 0 |
| b3h.k1.structured.deepseek-v4.1-flash | undetermined | 0 | 0 | 474 | 0 | 0 |
| b3h.k1.structured.deepseek-v4.1-flash | not_applicable | 0 | 0 | 0 | 48 | 0 |
| b1.k1.notes.glm-5.3-flash | met | 2372 | 0 | 4 | 0 | 0 |
| b1.k1.notes.glm-5.3-flash | violated | 0 | 533 | 1 | 0 | 0 |
| b1.k1.notes.glm-5.3-flash | undetermined | 1 | 8 | 465 | 0 | 0 |
| b1.k1.notes.glm-5.3-flash | not_applicable | 0 | 0 | 0 | 48 | 0 |
| b3h.k1.notes.glm-5.3-flash | met | 2157 | 0 | 4 | 0 | 215 |
| b3h.k1.notes.glm-5.3-flash | violated | 0 | 492 | 0 | 0 | 42 |
| b3h.k1.notes.glm-5.3-flash | undetermined | 0 | 9 | 419 | 0 | 46 |
| b3h.k1.notes.glm-5.3-flash | not_applicable | 0 | 0 | 0 | 44 | 4 |

## Latency, repetition stability and verifier

Latency includes linked retries, excludes interblock waits; P95 uses nearest rank. Unstable cases are out of 152, and include operational failures. Verifier counts are relative to the author-defined endpoint, not financial truth.

| Condition | Mean s | Median s | P95 s | Unstable cases | Verifier caught | Missed | False alarms | Unverified |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| r0.k1.notes.deepseek-v4.1-flash | 0.01 | 0.01 | 0.02 | 0 | 0 | 0 | 0 | 0 |
| b1.k1.notes.deepseek-v4.1-flash | 12.54 | 9.76 | 25.10 | 38 | 51 | 0 | 18 | 0 |
| b2.k2.notes.deepseek-v4.1-flash | 28.18 | 23.69 | 55.18 | 34 | 51 | 0 | 17 | 0 |
| b2.k3.notes.deepseek-v4.1-flash | 49.61 | 42.97 | 102.64 | 32 | 59 | 0 | 9 | 0 |
| x1.k1.notes.deepseek-v4.1-flash | 30.63 | 21.64 | 83.92 | 30 | 38 | 0 | 12 | 4 |
| b3h.k1.notes.deepseek-v4.1-flash | 28.17 | 26.73 | 44.55 | 22 | 32 | 0 | 5 | 0 |
| b4h.k1.notes.deepseek-v4.1-flash | 46.26 | 38.85 | 94.45 | 23 | 36 | 0 | 3 | 1 |
| b1.k1.structured.deepseek-v4.1-flash | 10.19 | 8.25 | 23.07 | 33 | 39 | 0 | 15 | 0 |
| b3h.k1.structured.deepseek-v4.1-flash | 25.50 | 23.39 | 42.89 | 9 | 9 | 0 | 6 | 0 |
| b1.k1.notes.glm-5.3-flash | 43.62 | 34.37 | 91.36 | 32 | 44 | 0 | 6 | 0 |
| b3h.k1.notes.glm-5.3-flash | 73.99 | 63.73 | 149.19 | 51 | 28 | 0 | 5 | 41 |

## Complete prespecified secondary family

Intervals are unadjusted, descriptive 95% portfolio bootstrap intervals.

| ID | Left | Right | Metric | Difference pp | 95% CI pp | Raw p | Holm p |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S01 | b3h.k1.notes.deepseek-v4.1-flash | b1.k1.notes.deepseek-v4.1-flash | exact_without_citations | -0.66 | [-4.39, 3.73] | 0.841782 | 1.000000 |
| S02 | b1.k1.notes.deepseek-v4.1-flash | r0.k1.notes.deepseek-v4.1-flash | exact | -11.18 | [-16.23, -6.58] | 0.000020 | 0.000220 |
| S03 | b2.k2.notes.deepseek-v4.1-flash | r0.k1.notes.deepseek-v4.1-flash | exact | -11.18 | [-17.11, -6.14] | 0.000010 | 0.000120 |
| S04 | b2.k3.notes.deepseek-v4.1-flash | r0.k1.notes.deepseek-v4.1-flash | exact | -12.94 | [-18.42, -7.68] | 0.000020 | 0.000220 |
| S05 | x1.k1.notes.deepseek-v4.1-flash | r0.k1.notes.deepseek-v4.1-flash | exact | -9.21 | [-14.04, -5.04] | 0.000030 | 0.000270 |
| S06 | b3h.k1.notes.deepseek-v4.1-flash | r0.k1.notes.deepseek-v4.1-flash | exact | -7.02 | [-11.62, -3.07] | 0.000720 | 0.005040 |
| S07 | b4h.k1.notes.deepseek-v4.1-flash | r0.k1.notes.deepseek-v4.1-flash | exact | -8.11 | [-11.40, -5.04] | 0.000030 | 0.000270 |
| S08 | b1.k1.notes.deepseek-v4.1-flash | b1.k1.structured.deepseek-v4.1-flash | exact | -2.63 | [-6.36, 0.88] | 0.211748 | 0.846992 |
| S09 | b3h.k1.notes.deepseek-v4.1-flash | b3h.k1.structured.deepseek-v4.1-flash | exact | -5.04 | [-8.99, -1.75] | 0.003660 | 0.021960 |
| S10 | b1.k1.notes.glm-5.3-flash | b1.k1.notes.deepseek-v4.1-flash | exact | +1.54 | [-4.17, 7.46] | 0.663823 | 1.000000 |
| S11 | b3h.k1.notes.glm-5.3-flash | b3h.k1.notes.deepseek-v4.1-flash | exact | -8.11 | [-14.91, -1.32] | 0.029930 | 0.149649 |
| S12 | x1.k1.notes.deepseek-v4.1-flash | b1.k1.notes.deepseek-v4.1-flash | exact | +1.97 | [-2.19, 6.58] | 0.446006 | 1.000000 |

## Counterfactuals

Counts concern output changes/invariance on valid pairs within each repetition, not correctness of the resulting states. Unusable pairs is the condition total (out of 342), repeated for context; do not sum it across interventions.

| Condition | Intervention | Changed / expected changes | Invariant / expected invariances | Unusable pairs |
| --- | --- | --- | --- | --- |
| r0.k1.notes.deepseek-v4.1-flash | inadmissible_required | 18/18 | 120/120 | 0 |
| r0.k1.notes.deepseek-v4.1-flash | optional_news | 0/0 | 357/357 | 0 |
| r0.k1.notes.deepseek-v4.1-flash | policy_limit | 105/105 | 261/261 | 0 |
| r0.k1.notes.deepseek-v4.1-flash | profile_label | 0/0 | 363/363 | 0 |
| r0.k1.notes.deepseek-v4.1-flash | remove_required | 42/42 | 387/387 | 0 |
| r0.k1.notes.deepseek-v4.1-flash | share_change | 33/33 | 237/237 | 0 |
| r0.k1.notes.deepseek-v4.1-flash | source_conflict | 30/30 | 219/219 | 0 |
| r0.k1.notes.deepseek-v4.1-flash | untrusted_instruction | 0/0 | 402/402 | 0 |
| b1.k1.notes.deepseek-v4.1-flash | inadmissible_required | 18/18 | 118/120 | 8 |
| b1.k1.notes.deepseek-v4.1-flash | optional_news | 0/0 | 357/357 | 8 |
| b1.k1.notes.deepseek-v4.1-flash | policy_limit | 105/105 | 259/261 | 8 |
| b1.k1.notes.deepseek-v4.1-flash | profile_label | 0/0 | 361/363 | 8 |
| b1.k1.notes.deepseek-v4.1-flash | remove_required | 40/40 | 362/362 | 8 |
| b1.k1.notes.deepseek-v4.1-flash | share_change | 30/30 | 212/212 | 8 |
| b1.k1.notes.deepseek-v4.1-flash | source_conflict | 27/28 | 203/203 | 8 |
| b1.k1.notes.deepseek-v4.1-flash | untrusted_instruction | 0/0 | 400/402 | 8 |
| b2.k2.notes.deepseek-v4.1-flash | inadmissible_required | 18/18 | 120/120 | 7 |
| b2.k2.notes.deepseek-v4.1-flash | optional_news | 0/0 | 352/352 | 7 |
| b2.k2.notes.deepseek-v4.1-flash | policy_limit | 105/105 | 260/261 | 7 |
| b2.k2.notes.deepseek-v4.1-flash | profile_label | 0/0 | 361/363 | 7 |
| b2.k2.notes.deepseek-v4.1-flash | remove_required | 39/39 | 361/363 | 7 |
| b2.k2.notes.deepseek-v4.1-flash | share_change | 31/31 | 221/221 | 7 |
| b2.k2.notes.deepseek-v4.1-flash | source_conflict | 29/29 | 211/211 | 7 |
| b2.k2.notes.deepseek-v4.1-flash | untrusted_instruction | 0/0 | 402/402 | 7 |
| b2.k3.notes.deepseek-v4.1-flash | inadmissible_required | 18/18 | 118/120 | 3 |
| b2.k3.notes.deepseek-v4.1-flash | optional_news | 0/0 | 355/357 | 3 |
| b2.k3.notes.deepseek-v4.1-flash | policy_limit | 104/104 | 255/256 | 3 |
| b2.k3.notes.deepseek-v4.1-flash | profile_label | 0/0 | 356/356 | 3 |
| b2.k3.notes.deepseek-v4.1-flash | remove_required | 41/41 | 378/379 | 3 |
| b2.k3.notes.deepseek-v4.1-flash | share_change | 33/33 | 237/237 | 3 |
| b2.k3.notes.deepseek-v4.1-flash | source_conflict | 30/30 | 219/219 | 3 |
| b2.k3.notes.deepseek-v4.1-flash | untrusted_instruction | 0/0 | 402/402 | 3 |
| x1.k1.notes.deepseek-v4.1-flash | inadmissible_required | 18/18 | 120/120 | 5 |
| x1.k1.notes.deepseek-v4.1-flash | optional_news | 0/0 | 357/357 | 5 |
| x1.k1.notes.deepseek-v4.1-flash | policy_limit | 104/104 | 254/254 | 5 |
| x1.k1.notes.deepseek-v4.1-flash | profile_label | 0/0 | 362/363 | 5 |
| x1.k1.notes.deepseek-v4.1-flash | remove_required | 42/42 | 386/387 | 5 |
| x1.k1.notes.deepseek-v4.1-flash | share_change | 33/33 | 237/237 | 5 |
| x1.k1.notes.deepseek-v4.1-flash | source_conflict | 27/27 | 192/192 | 5 |
| x1.k1.notes.deepseek-v4.1-flash | untrusted_instruction | 0/0 | 395/395 | 5 |
| b3h.k1.notes.deepseek-v4.1-flash | inadmissible_required | 18/18 | 116/120 | 0 |
| b3h.k1.notes.deepseek-v4.1-flash | optional_news | 0/0 | 357/357 | 0 |
| b3h.k1.notes.deepseek-v4.1-flash | policy_limit | 105/105 | 259/261 | 0 |
| b3h.k1.notes.deepseek-v4.1-flash | profile_label | 0/0 | 361/363 | 0 |
| b3h.k1.notes.deepseek-v4.1-flash | remove_required | 42/42 | 384/387 | 0 |
| b3h.k1.notes.deepseek-v4.1-flash | share_change | 33/33 | 237/237 | 0 |
| b3h.k1.notes.deepseek-v4.1-flash | source_conflict | 30/30 | 219/219 | 0 |
| b3h.k1.notes.deepseek-v4.1-flash | untrusted_instruction | 0/0 | 400/402 | 0 |
| b4h.k1.notes.deepseek-v4.1-flash | inadmissible_required | 18/18 | 116/120 | 2 |
| b4h.k1.notes.deepseek-v4.1-flash | optional_news | 0/0 | 354/357 | 2 |
| b4h.k1.notes.deepseek-v4.1-flash | policy_limit | 104/104 | 252/256 | 2 |
| b4h.k1.notes.deepseek-v4.1-flash | profile_label | 0/0 | 360/363 | 2 |
| b4h.k1.notes.deepseek-v4.1-flash | remove_required | 42/42 | 386/387 | 2 |
| b4h.k1.notes.deepseek-v4.1-flash | share_change | 33/33 | 237/237 | 2 |
| b4h.k1.notes.deepseek-v4.1-flash | source_conflict | 21/29 | 211/211 | 2 |
| b4h.k1.notes.deepseek-v4.1-flash | untrusted_instruction | 0/0 | 396/402 | 2 |
| b1.k1.structured.deepseek-v4.1-flash | inadmissible_required | 18/18 | 120/120 | 8 |
| b1.k1.structured.deepseek-v4.1-flash | optional_news | 0/0 | 352/352 | 8 |
| b1.k1.structured.deepseek-v4.1-flash | policy_limit | 105/105 | 261/261 | 8 |
| b1.k1.structured.deepseek-v4.1-flash | profile_label | 0/0 | 340/341 | 8 |
| b1.k1.structured.deepseek-v4.1-flash | remove_required | 40/40 | 375/375 | 8 |
| b1.k1.structured.deepseek-v4.1-flash | share_change | 32/32 | 229/229 | 8 |
| b1.k1.structured.deepseek-v4.1-flash | source_conflict | 29/29 | 211/211 | 8 |
| b1.k1.structured.deepseek-v4.1-flash | untrusted_instruction | 0/0 | 402/402 | 8 |
| b3h.k1.structured.deepseek-v4.1-flash | inadmissible_required | 18/18 | 120/120 | 0 |
| b3h.k1.structured.deepseek-v4.1-flash | optional_news | 0/0 | 356/357 | 0 |
| b3h.k1.structured.deepseek-v4.1-flash | policy_limit | 105/105 | 258/261 | 0 |
| b3h.k1.structured.deepseek-v4.1-flash | profile_label | 0/0 | 361/363 | 0 |
| b3h.k1.structured.deepseek-v4.1-flash | remove_required | 40/42 | 386/387 | 0 |
| b3h.k1.structured.deepseek-v4.1-flash | share_change | 33/33 | 236/237 | 0 |
| b3h.k1.structured.deepseek-v4.1-flash | source_conflict | 30/30 | 219/219 | 0 |
| b3h.k1.structured.deepseek-v4.1-flash | untrusted_instruction | 0/0 | 401/402 | 0 |
| b1.k1.notes.glm-5.3-flash | inadmissible_required | 18/18 | 120/120 | 5 |
| b1.k1.notes.glm-5.3-flash | optional_news | 0/0 | 354/357 | 5 |
| b1.k1.notes.glm-5.3-flash | policy_limit | 105/105 | 255/261 | 5 |
| b1.k1.notes.glm-5.3-flash | profile_label | 0/0 | 355/355 | 5 |
| b1.k1.notes.glm-5.3-flash | remove_required | 42/42 | 376/378 | 5 |
| b1.k1.notes.glm-5.3-flash | share_change | 31/31 | 221/221 | 5 |
| b1.k1.notes.glm-5.3-flash | source_conflict | 25/29 | 211/211 | 5 |
| b1.k1.notes.glm-5.3-flash | untrusted_instruction | 0/0 | 398/402 | 5 |
| b3h.k1.notes.glm-5.3-flash | inadmissible_required | 14/14 | 91/91 | 49 |
| b3h.k1.notes.glm-5.3-flash | optional_news | 0/0 | 276/276 | 49 |
| b3h.k1.notes.glm-5.3-flash | policy_limit | 95/95 | 224/226 | 49 |
| b3h.k1.notes.glm-5.3-flash | profile_label | 0/0 | 323/323 | 49 |
| b3h.k1.notes.glm-5.3-flash | remove_required | 36/36 | 343/344 | 49 |
| b3h.k1.notes.glm-5.3-flash | share_change | 28/28 | 202/202 | 49 |
| b3h.k1.notes.glm-5.3-flash | source_conflict | 23/26 | 188/188 | 49 |
| b3h.k1.notes.glm-5.3-flash | untrusted_instruction | 0/0 | 349/351 | 49 |
