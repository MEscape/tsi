# Evaluation protocol (pre-registration)

Status: **v1.0, frozen 2026-11-15.** The owner approved the proposed defaults (message "continue
recommended") before any run took place, so they are binding from this commit (ADR-0009, rule 5).
All numbers were my proposed defaults, chosen
so that a pass is unlikely by chance and a fail is informative. They are not derived from data and
may be changed only **before** the first run, or afterwards by a dated amendment with a reason.

## 1. Scope
Governs experiments E0 to E5 in `docs/research/research_roadmap.md` and the hypotheses of ADR-0007
(RQ1, RQ2, RQ3). Public-data experiments (E6) need their own addendum after licence checks.

## 2. Common set-up
- **Seeds:** 30 per scenario and parameter setting (the novelty assessment requires at least 20).
  Master seeds 1 to 30; child seeds per entity and channel.
- **System size:** default 8 entities, 24 channels (including 3 context channels), 4,000 time steps
  per run; sensitivity runs at 4 and 16 entities.
- **Causal order:** detectors process batches in time order and use only past data.
- **Ground truth** is readable only inside `evaluation`. Detectors see observation batches only.
- **Manifest** per run: scenario hash, seed, detector-configuration hash, `uv.lock` hash, code
  revision, protocol version, metrics. All runs are reported, including failed ones.
- **Statistics:** mean and 95 percent bootstrap confidence interval over seeds (10,000 resamples);
  paired comparisons use the per-seed difference.

## 3. Scenario catalogue (simulator requirements)

| ID | Description | Purpose |
|---|---|---|
| S0 | Value anomalies: spikes and level shifts on single channels | Sanity check of baselines |
| S1 | Relation change with **unchanged marginals**: coupling strength between a pair changes, each channel's mean and variance stay fixed | Core test: must defeat M0 |
| S2 | Legitimate regime change: coupling changes as a known function of a context channel; **no fault** | Measures false alarms at regime changes (RQ1) |
| S3 | Regime change with a simultaneous true relation fault | Fault versus regime separation |
| S4 | Gradual drift of a coupling | Adaptation and delay |
| S5 | Observation-process faults: stuck sensor, offset, communication outage | Robustness; labelled separately from system anomalies (ADR-0002) |
| S6 | Missingness 0, 10, 25, 40 percent, at random and in bursts | Robustness (E3) |

Each scenario records the true coupling graph over time, regime intervals, fault intervals and
observation-process faults as ground truth.

## 4. Definitions
- **Alarm:** a detector output naming a relation (or channel) and a time.
- **True change:** a ground-truth interval during which a named relation is faulty.
- **Tolerance window W:** 2 window lengths of the detector configuration, fixed per scenario family
  before runs.
- **True positive:** at least one alarm on the correct relation in [start, start + W] of a true change.
  **Detection delay:** time from the start of the change to the first such alarm.
- **False alarm:** an alarm on a relation outside every true change interval extended by W.
- **False alarms per regime change (FAR-RC):** false alarms in [t, t + W] after each legitimate regime
  change t, averaged over regime changes (S2).
- **No point adjustment** and no credit for alarms far from the change; metrics are event-level and
  delay-aware, in the spirit of the streaming scoring of `lavin2015nab`.
- **Localisation F1:** precision and recall over (relation, change) pairs.
- **Calibration error:** relative deviation of the empirical false-alarm rate on fault-free
  stretches from the nominal level.

## 5. Hypotheses and decision rules (frozen at commit time)

| ID | Claim | Experiment | Supported only if all hold | Rejected if |
|---|---|---|---|---|
| E0 | Harness is deterministic and leak-free | all | Same seed gives identical data (golden hash); shuffling identifiers and metadata leaves detector output unchanged; a classifier on metadata alone predicts labels no better than chance (AUROC below 0.55) | Any check fails: fix before proceeding |
| E0b | Scenario S1 is not trivial | S1 | M0 recall at a matched false-alarm rate is at most 0.10 | M0 recall above 0.10: redesign S1 |
| RQ3 | Simple baselines are not enough | S1 to S4 | M3 beats M1 and M2 on localisation F1 with the lower bound of the 95 percent CI of the paired difference above 0 | A simple baseline matches or beats M3 (CI includes 0 or is below): stop describing a mechanism (ADR-0007, stop rule) |
| RQ1 / H1 | Context conditioning reduces false alarms at regime changes | S2, S3 | FAR-RC of M3 is at least 30 percent lower than M2 (relative); median detection delay of M3 is at most 10 percent worse; recall of M3 is at least recall of M2 minus 0.02; paired CI excludes 0 | Any condition fails |
| RQ1b | Context is needed | S2, S3 | M3 with context withheld (reduces to M2) loses at least half of M3's FAR-RC improvement | Ablation matches M3 |
| E3 | Robustness to missingness | S6 | Localisation F1 at 25 percent missingness at least 70 percent of F1 at 0 percent | Below 70 percent |
| E4 | Calibration holds under drift | S4 | Calibration error at most 25 percent relative on fault-free stretches | Above 25 percent |
| RQ2 / E5 | Same core, configured only, works on two other simulated domain profiles | S1 to S3 in city, automotive and IT profiles | Localisation F1 in each other domain at least 80 percent of the in-domain value, with no domain code added to the core (architecture tests stay green) | Below 80 percent or any core change needed |

Primary metric for ranking: localisation F1; secondary: FAR-RC, delay, calibration error, cost.

## 6. Outcomes and what may be claimed
- RQ3 rejected: record the negative result; no mechanism claim.
- RQ1 supported but RQ2 rejected: "context conditioning helped within a simulated domain; transfer
  not shown", nothing more.
- All supported: still **only simulated evidence**. No novelty or universality claim before Stage 2
  to 4 of `benchmark_strategy.md` and a closer prior-art check (CHASM, CGSTA, CANDI,
  Causal-RuLSIF read in full).

## 7. Amendments
- 2026-11-15: v0.1 thresholds approved unchanged and frozen as v1.0. No run had taken place.
- 2026-11-15, **before the first registered run** (A1): operational definitions that v1.0 left open.
  - *Matched false-alarm rate:* 1.0 false-alarm episode per 1,000 steps. For each run and detector,
    the operating threshold is the lowest of 40 score quantiles (plus "no alarms") whose rate is at
    most that value. The choice uses the run's ground truth; it is an evaluation device for
    comparing detectors at equal false-alarm rate, not a description of deployment.
  - *Episode merge gap:* 50 steps. *Tolerance window W:* 200 steps (twice the M1 window of 100).
  - *Matching modes:* `strict` (same relation, or same entity for a channel alarm on a value event)
    and `lenient` (any alarm involving an entity of the event). E0b uses `lenient`, pooled over
    seeds 1 to 30 of S1, so that even a detector that cannot name relations gets the benefit of the
    doubt.
  - *Scenario parameters for the registered run:* S1 and S0 factory defaults (8 entities, 4,000
    steps, autocorrelation 0.7, seasonal amplitude 0.5; S1: two pairs change from 0.8 to 0.0; S0: 10
    spikes and 4 level shifts), master seeds 1 to 30.
  - *Detector settings:* the defaults in the code at the commit that holds this amendment. M0's
    seasonal-naive residual variant (section 4 of the baseline list) is **not implemented**; M0 is the
    EWMA z-score only. M2 (lagged coefficients) is kept as specified even though ADR-0012 now explains
    why it cannot see S1.
  - *E0 leakage in this increment:* identifier-and-column-order invariance for every baseline, and a
    structural check that the metadata (timestamps, status) is constant, hence label-free. The
    classifier-based metadata test (AUROC below 0.55) waits for scenarios with missingness.
  - *Disclosure:* before this amendment I ran all four baselines on S1 seeds 1 to 10 to set the
    expectations of unit tests (exploratory). It used exactly the values above, which I had chosen
    before seeing any result; no scenario or detector parameter was changed afterwards. Seeds 1 to 10
    are therefore not unseen for E0b. E0b checks the design of S1 and is not a test of the candidate
    method; RQ1 to RQ3 and E2 to E5 have not been run.
- 2026-11-15, **after the E0/E0b run, before any run of RQ1 to RQ3 or E2 to E5** (A2): the static
  baseline for RQ1, RQ1b and RQ3 is the **strongest of M2 and M2r**, which on S1 is M2r (59 of 60
  changes found against 0 for M2). This is a post-hoc change prompted by results; it makes the
  hypotheses harder to confirm, never easier. The criteria in section 5 otherwise stand, with "M2"
  read as "the strongest static baseline". Results are in `docs/experiments/results_e0_e1.md`.
- Observation on E0b (no change to the criterion): the registered test passed at its limit (0.100) and
  the result is consistent with chance level; see the interpretation in the results document.
- 2026-11-15, **before any run of S2 or S3** (A3): (a) a static linear model with the context as
  exogenous input (VARX; the idea of dynamic mode decomposition with control, see
  `docs/research/prior_art_deep_read.md`) joins the comparator set; the "strongest static baseline" of
  A2 becomes the strongest of M2, M2r and VARX. (b) Average run lengths (ARL0, ARL1) are reported in
  addition to the section 4 metrics, with no pass criterion attached, so results can be read against
  the literature. (c) Before any comparison with spectral or Granger-type detectors a scenario with
  lagged coupling (S1b) must exist, because S1 cannot show them (ADR-0012). (d) ADR-0013 (proposed)
  defines the S2/S3 scenarios and FAR-RC bookkeeping.
- 2026-11-15 (A4, **before any run of RQ1**): interpretation only, no change of criteria. Per ADR-0007
  (amendment) RQ1 confirms an established multimode-monitoring principle. A supported RQ1 is not a
  novelty claim; an unsupported RQ1 is surprising and must first trigger an inspection of the simulator
  (S2 and S3 definitions, mode structure) before any statement about the method.
- 2026-11-15, **before any registered S2 or S3 run** (A5): two design corrections found by an exploratory
  probe.
  *Disclosure of the probe:* I ran the four baselines on S2, S3a and S3b (seeds 1 to 10) at the oracle
  matched-false-alarm operating point, with faults defined as an absolute correlation of -0.5. Results:
  false alarms per regime change were about 0 for M2r (the oracle threshold removes them), and M2r found
  20 of 20 faults on S3a, because such a fault is larger than the difference between the regimes (0.8
  against 0.2), so a static detector can separate them by threshold alone. These runs were exploratory,
  not registered.
  (a) *Faults are relative:* a fault changes the pair's correlation by -0.5 relative to the correlation
  of the mode in force (`fault_delta`), so with the defaults it is smaller than the regime gap (0.5
  against 0.6). The factories of S3a and S3b now do this.
  (b) *Operating point for RQ1, RQ1b and RQ3:* each detector's threshold is **fixed on calibration runs**
  and then applied unchanged on the evaluation seeds. Calibration runs are clean stationary systems
  (no faults, no regime changes) of 4,000 steps on seeds 101 to 110, disjoint from the evaluation seeds:
  C0 with the mode-0 structure and C1 with the mode-1 structure. The threshold is the lowest of 40 score
  quantiles with at most 1 false episode per 1,000 steps pooled over the calibration runs. Static
  baselines (M2, M2r, VARX without mode information) are calibrated on C0 only, because they are fitted
  on the start of the run, which is in mode 0; mode-aware detectors (M3) on C0 and C1. This is
  deployable, unlike the oracle choice, and makes FAR-RC and recall comparable. The oracle matched-FAR
  point remains as a secondary report. E0, E0b and E1 are unaffected.
  (c) The criteria of section 5 for RQ1, RQ1b and RQ3 are evaluated at this operating point.
  *Second probe, after the implementation of (a) and (b)* (exploratory, not registered): calibration on C0
  with seeds 901 to 904, evaluation on S1, S2, S3a, S3b with seeds 701 to 710, all four baselines.
  Observed: at the calibrated threshold the static residual-correlation detector (M2r) raised 2.7
  false episodes per regime change on S2 (the oracle operating point had shown 0.0) and still found all
  faults on S3a and S3b; M1 raised 0.9 per regime change and found 4 of 20 (S3a) and 14 of 20 (S3b)
  faults; M0 and M2 found none. These seeds are outside the registered ranges (1 to 30 for evaluation,
  101 to 110 for calibration) and are used only by unit tests and probes.
- 2026-11-30, **before re-baselining E0/E0b/E1 and before any registered E2 run** (A6): four
  methodological corrections discovered by auditing the evaluation harness and committed E0/E1
  manifest (plus non-registered seeds 701 to 750 and 901 to 904).
  (a) *Exact threshold selection:* `at_matched_far` and `calibrate_threshold` replace the 40-point
  linear quantile grid over raw alarm streams with an exact descending score-level sweep, choosing
  the lowest unique alarm score $\tau$ such that $\mathrm{FAR}(t) \le \text{target}$ for all
  $t \ge \tau$ (or $+\infty$ if none). The 40-quantile grid had a 2.56% tail gap that pinned dense
  relation detectors (M1, M2, and M2r on clean runs) to `max(scores)`, capping M1 at 1 episode per
  run on S1 and calibrating dense detectors ~16x to 40x stricter than the nominal FAR target. The
  exact sweep is monotone-safe against episode splitting and invariant to lowering
  `report_threshold`.
  (b) *Event-level precision for Localisation F1:* `precision` is computed at event level as
  `n_detected / (n_detected + n_false_episodes)` (undefined when the denominator is 0), matching
  section 4 ("precision and recall over (relation, change) pairs"). Previously, late alarms in
  `(start + W, end + W]` and fragmented episodes over long faults counted as extra true episodes
  and inflated precision even when `n_detected == 0`.
  (c) *Mode-faithful calibration scenarios C0 and C1:* `c0_clean` and `c1_clean` carry a
  `ContextSpec` matching S2's two operating modes (`switches=()`, `initial_mode=0` for C0 and
  `initial_mode=1` with `mean_shift=1.0` for C1), so they emit `ctx.mode` and match S2's per-mode
  marginals and correlations while remaining fault-free and switch-free.
  (d) *Disjoint reference-fit vs. threshold-calibration seeds:* any detector that learns per-mode or
  exogenous references from clean historical runs (M3, VARX) fits its model parameters on clean
  C0/C1 seeds 201 to 205, strictly disjoint from threshold-calibration seeds 101 to 110 and
  evaluation seeds 1 to 30, preventing in-sample threshold optimism.
  (e) *S3a/S3b reliability & balance:* `s3a_faults_in_stable_regimes` previously failed with
  `ValueError` on ~10% of default seeds (~24% at `transition_steps=50`) when random switch jitter
  left fewer than 2 stable stretches of length >= 300, and both S3a and S3b placed ~67% of faults
  in mode 1. Stable-stretch placement and mode-balanced fault selection are corrected before any
  registered E2 run.
- Simulator limits that bound the claims of S1 to S3 are in ADR-0012.

Each future amendment is listed here with date, reason and whether any run preceded it.

## 8. Known weaknesses of this protocol
- The thresholds are judgement, not derived; a different team might choose differently.
- The simulator defines what "relation change" is, so results depend on its design. This is why E0b
  and a trivial-baseline check exist, and why real-data stages follow.
- 30 seeds give tight intervals only if between-seed variance is moderate; the protocol should be
  re-examined after E0 if it is not.
