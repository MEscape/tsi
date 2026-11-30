# Results: E0, E0b, E1 and S1 baseline characterisation

Protocol: v1.0 with amendment A1. Seeds 1 to 30. Code revision: unversioned (no git repository).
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

## Interpretation (written after the run)

1. **E0 passes.** No baseline's output depends on channel identifiers or column order on 30 seeds, and
   the metadata carries no label information. This is the structural form of the check only (see
   protocol amendment A1).
2. **E0b passes at the boundary, and that deserves caution.** The pooled lenient recall of M0 is
   exactly 0.100 (6 of 60), the limit of the criterion; the bootstrap interval reaches 0.200. Under
   purely random alarms at this false-alarm rate one expects about 5 percent
   (about 4 false episodes per 4,000-step run, times 2 of 8 channels involved, times a window of
   200 of 4,000 steps). 6 of 60 is consistent with that. The honest reading is: *M0 shows no sign of
   seeing the change; it is at chance level.* The criterion, as registered, is a weak test (a point
   estimate against a limit equal to about twice chance), and a future criterion could instead require
   "not distinguishable from chance".
3. **Baseline picture on S1** (not a test of the candidate method):
   - M2r (static VAR, residual-correlation deviation) finds 59 of 60 changes at a mean false-alarm
     rate of 0.15 per 1,000 steps, with a median delay of 144 steps.
   - M1 (rolling correlation with an adaptive reference) finds 26 of 60. Spurious correlations from
     the seasonal components inside a 100-row window make its scores noisy.
   - M2 (lagged coefficients) finds none. This follows from the construction of S1 (ADR-0012), not
     from a weakness of lag-based methods in general.
   - M0 is at chance level, as intended.
4. **M2r is strong here for a reason that will not carry over.** S1 has no legitimate regime changes
   and the first 500 rows are guaranteed clean, which is the best case for a static reference. Scenario
   S2 (legitimate regime change) is where a static reference should fail, and that is exactly what
   hypothesis H1 is about. M2r's strength on S1 is therefore no evidence for or against H1.
5. **For RQ3 the bar is M2r, not M1 or M2.** See amendment A2 in the protocol.

## Not shown
No claim about the candidate method, about regime changes, missing data, drift, other domains or real
data. Seeds 1 to 10 had been seen in exploration (protocol A1).

## Reproduction note (2026-11-15)
After the role-aware detector refactor (ADR-0013, step D-01) the experiment was run again. All
numbers in this document are unchanged; only the recorded code revision differs (see
`experiments/e0_e1/results/manifest.json`).

## Amendment A6 Re-baseline (2026-11-30)
Auditing `experiments/e0_e1/results/manifest.json` revealed that the A1 40-quantile threshold grid
pinned dense relation detectors (`m1` at ~7,839 alarms/run; `m2` at ~13,663 alarms/run) to
`max(scores)` (`max_eps = 1` on 30/30 seeds), artificially capping `m1` at $\le 0.50$ recall
(`0.433`, `FAR = 0.00`). Under Amendment A6 (exact descending score-level sweep + event-level
precision), re-running `experiments/e0_e1/run.py` on seeds 1 to 30 gives:

| Detector | Strict recall (A6) | 95% CI | Lenient recall | Mean F1 | Mean FAR /1000 | Median delay |
|---|---|---|---|---|---|---|
| m0 (m0-ewma-zscore) | 0.000 | 0.000 to 0.000 | 0.100 | 0.000 | 1.00 | - |
| m1 (m1-rolling-correlation) | 0.967 | 0.917 to 1.000 | 0.983 | 0.486 | 1.00 | 79 |
| m2 (m2-var-coefficient) | 0.000 | 0.000 to 0.000 | 0.167 | 0.000 | 1.00 | - |
| m2r (m2r-var-residual) | 1.000 | 1.000 to 1.000 | 1.000 | 0.500 | 1.00 | 71 |

E0 PASS; E0b PASS (`0.100`, 6/60); E1 M0 on S0 strict recall `0.862` (362/420). Every detector now
operates cleanly at the matched 1.00 FAR/1000 target.
