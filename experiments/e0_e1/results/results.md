# Results: E0, E0b, E1 and S1 baseline characterisation

Protocol: v1.0 with amendment A6 (exact threshold sweep, event-level precision). Seeds 1 to 30. Code revision: 2c86d47e2c2cdd2679b3c359b16c698d7fa064c4.
`uv.lock` SHA-256: b6a417749b69c3fd10a08fed29841c870627d2aee33a047b36c338987cde9b30.
Settings: tolerance 200 steps, merge gap 50, matched false-alarm rate 1.0 per 1000 steps.

## Checks

| Check | Criterion | Result | Verdict |
|---|---|---|---|
| E0 identifier and column-order invariance | no differences for any baseline on 30 seeds | m0: 0 differences, m1: 0 differences, m2: 0 differences, m2r: 0 differences | PASS |
| E0 metadata label-free (structural) | timestamps regular, no missing cells | True | PASS |
| E0 determinism | same seed, identical data | covered by golden-hash unit tests | see test suite |
| E0b S1 is not solvable by marginals | M0 pooled lenient recall <= 0.1 | 0.100 (6/60; 95% CI 0.033 to 0.200) | PASS |
| E1 M0 on S0 value anomalies (sanity) | informative only | strict recall 0.862 (362/420), mean false-alarm rate 1.00 | n/a |

## S1: pooled over 30 seeds, at the matched false-alarm rate

Recall is pooled over 60 true relation changes (2 per run); the interval is a 95% bootstrap over seeds. Delay is the median over runs of the per-run median, in steps.

| Detector | Strict recall | 95% CI | Lenient recall | Mean F1 | Mean FAR /1000 | Max FAR /1000 | Median delay |
|---|---|---|---|---|---|---|---|
| m0 (m0-ewma-zscore) | 0.000 | 0.000 to 0.000 | 0.100 | 0.000 | 1.00 | 1.00 | - |
| m1 (m1-rolling-correlation) | 0.967 | 0.917 to 1.000 | 0.983 | 0.486 | 1.00 | 1.00 | 79 |
| m2 (m2-var-coefficient) | 0.000 | 0.000 to 0.000 | 0.167 | 0.000 | 1.00 | 1.00 | - |
| m2r (m2r-var-residual) | 1.000 | 1.000 to 1.000 | 1.000 | 0.500 | 1.00 | 1.00 | 71 |

## What these numbers do and do not show

- They characterise four baselines on one simulated scenario family. They are **not** a test of the candidate method (M3 and scenario S2 do not exist), so RQ1 to RQ3 are untested.
- Operating thresholds were chosen per run with knowledge of the ground truth (protocol A1); real deployments cannot do that.
- S1 couples channels contemporaneously. Detectors built on lagged coefficients (M2) cannot see such a change by construction (ADR-0012); a low M2 score is a statement about the simulator as much as about the method.
- Seeds 1 to 10 were used for exploration before the amendment (disclosed in the protocol).
