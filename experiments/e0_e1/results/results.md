# Results: E0, E0b, E1 and S1 baseline characterisation

Protocol: v1.0 with amendment A1. Seeds 1 to 30. Code revision: 199e22f1752b8161b8902a70b7764ea1773c07c4.
`uv.lock` SHA-256: b6a417749b69c3fd10a08fed29841c870627d2aee33a047b36c338987cde9b30.
Settings: tolerance 200 steps, merge gap 50, matched false-alarm rate 1.0 per 1000 steps.

## Checks

| Check | Criterion | Result | Verdict |
|---|---|---|---|
| E0 identifier and column-order invariance | no differences for any baseline on 30 seeds | m0: 0 differences, m1: 0 differences, m2: 0 differences, m2r: 0 differences | PASS |
| E0 metadata label-free (structural) | timestamps regular, no missing cells | True | PASS |
| E0 determinism | same seed, identical data | covered by golden-hash unit tests | see test suite |
| E0b S1 is not solvable by marginals | M0 pooled lenient recall <= 0.1 | 0.100 (6/60; 95% CI 0.033 to 0.200) | PASS |
| E1 M0 on S0 value anomalies (sanity) | informative only | strict recall 0.848 (356/420), mean false-alarm rate 0.85 | n/a |

## S1: pooled over 30 seeds, at the matched false-alarm rate

Recall is pooled over 60 true relation changes (2 per run); the interval is a 95% bootstrap over seeds. Delay is the median over runs of the per-run median, in steps.

| Detector | Strict recall | 95% CI | Lenient recall | Mean FAR /1000 | Max FAR /1000 | Median delay |
|---|---|---|---|---|---|---|
| m0 (m0-ewma-zscore) | 0.000 | 0.000 to 0.000 | 0.100 | 0.79 | 1.00 | - |
| m1 (m1-rolling-correlation) | 0.433 | 0.367 to 0.483 | 0.433 | 0.00 | 0.00 | 108 |
| m2 (m2-var-coefficient) | 0.000 | 0.000 to 0.000 | 0.017 | 0.25 | 0.25 | - |
| m2r (m2r-var-residual) | 0.983 | 0.950 to 1.000 | 1.000 | 0.15 | 1.00 | 144 |

## What these numbers do and do not show

- They characterise four baselines on one simulated scenario family. They are **not** a test of the candidate method (M3 and scenario S2 do not exist), so RQ1 to RQ3 are untested.
- Operating thresholds were chosen per run with knowledge of the ground truth (protocol A1); real deployments cannot do that.
- S1 couples channels contemporaneously. Detectors built on lagged coefficients (M2) cannot see such a change by construction (ADR-0012); a low M2 score is a statement about the simulator as much as about the method.
- Seeds 1 to 10 were used for exploration before the amendment (disclosed in the protocol).
