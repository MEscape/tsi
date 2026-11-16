# Novelty assessment

Status: Phase 2, **preliminary**, 2026-11-14. Based on the verified core in `literature_review.md`; 16 of the 24 requested areas are still unresearched and 8 are only partly covered (updated after Stage 2b). A negative conclusion here is reliable (prior art exists); a positive conclusion is **not** (I may have missed prior art).

## Update after L-29 (2026-11-15)

A search of the multimode process monitoring literature (extracts only) shows that mode-aware monitoring of variable correlations, including separate transition modelling, is an established field (`prior_art_deep_read.md`, section "L-29 result"). **H1 is therefore not a candidate for a novelty claim.** Remaining value lies in the harness, the controlled comparison, the separation of fault types, calibration and cross-domain testing (G5), none of which is claimed as novel either.

## Update after Stage 2c (2026-11-15)

A deeper read of the closest prior art (`prior_art_deep_read.md`) found one closer relative of H1 than before (dynamic mode decomposition *with control*, abstract level) and confirmed that the global spectral method CHASM would, by construction, not see our scenario S1. The gate outcome is unchanged and the probability of a novelty claim for H1 is lower. CGSTA and the extracts-only papers have not been read in full.

## Update after Stage 2b (2026-11-14)

**Gate outcome: no defensible novel technical contribution identified.** C1 (benchmark) is largely pre-empted; H1 is a combination of existing ideas and is retained only as an empirical question; G5 (cross-domain transfer of relation-change detection) is the one gap with no direct occupant found. Details in `stage_2b_report.md`. The original verdict below remains valid and is now strengthened.

## Verdict

1. **"TSI" as originally defined is not a novel technology.** "Learning, modelling and predicting the behaviour of dynamic, interconnected systems through temporal, contextual and relational information" names a field, not a mechanism. Each capability in the definition has verified prior art (sections A and E).
2. **No defensible *algorithmic* novelty has been identified yet.** The closest candidate (H1 below) sits next to several existing method families and would need to win an experiment to count.
3. **The most defensible contribution so far is evaluative**: a reproducible simulation-and-evaluation protocol whose ground truth includes relations, their changes, operating context, and observation faults (gap G1). It is real and useful but is a benchmark, not a "new AI technology".
4. **Recommendation:** redefine TSI as a narrower research programme (section C) and let experiments decide whether the claim is a mechanism or only a benchmark. If the experiments fail, say so and keep the benchmark, or stop.

## A. Existing capabilities (what already works)

| Capability | Existing evidence | Level |
|---|---|---|
| Cross-domain pre-trained forecasting / analysis models | Chronos, MOMENT (V1), Moirai, Lag-Llama, Timer (V0) | Emerging, open weights available |
| Multivariate anomaly detection using inter-sensor structure | GCAD (V1), GDN, TranAD, GSC-MAD (V0) | Established research |
| Causal-structure discovery in time series | PCMCI (V1), neural Granger (V0), NRI (V1) | Established research |
| Detection of changes in dependence structure | structural change-points, CHASM, Causal-RuLSIF, async change-points, Markov-switching patent (V0) | Established research, several families |
| Online calibration under shift | ACI (V1) | Established research |
| Handling distribution shift in detectors | CANDI, CGSTA (V0, 2026 preprints) | Emerging |
| Large-scale evaluation of anomaly detectors | Schmidl et al., TimeEval (V1); Wu & Keogh critique (V1) | Established |

## B. Missing or insufficiently solved capabilities (candidate, unverified)

Taken from `research_gaps.md`: G1 relation-level ground-truth evaluation; G2 separating relation faults from legitimate regime changes; G3 calibrated relation-level uncertainty; G4 one core for scalar series and events; G5 cross-domain transfer of structure detectors; G6 continual relational learning (not researched).

## C. Proposed technical contribution (hypotheses, not claims)

**Candidate working definition (for the Phase 3 decision):**

> TSI is an experimental framework for **relation-aware change intelligence**: detecting, localising and quantifying uncertainty about changes in the *relationships* between entities of a monitored system, while distinguishing them from changes in operating context, evaluated with reproducible ground truth across entity types.

Two separable parts:

- **C1: Evaluation protocol and generator (addresses G1).** Seeded simulation of coupled entities with ground truth for: coupling graph, time of structural change, operating context, fault vs legitimate shift, missingness/outage processes. Metrics: detection delay, false alarms per regime change, relation-level localisation, calibration. Reuses TimeEval-style conventions where possible.
- **C2: Method hypothesis H1 (addresses G2, partly G3).** *Context-conditioned relation baselines with online-calibrated per-relation deviation scores.* Each relation's expected behaviour is predicted given observed context (e.g. load, mode), deviations are standardised, and thresholds are calibrated online with a conformal-style update.

### Component classification (per the brief)

| Component | Class |
|---|---|
| Windowing, standardisation, seasonal/statistical baselines | Established technology, reused |
| Pairwise predictive-dependence estimation (Granger-style) | Established; adapted from GCAD/Granger literature |
| Static "normal pattern" deviation score | Established (GCAD); used as the baseline to beat |
| Conditioning the normal relation pattern on observed context | **Unvalidated research hypothesis**; prior art is nearby (G2 "against") |
| Online threshold calibration via adaptive conformal update | Adaptation of existing method (ACI) |
| Per-relation (not per-target) calibration claim | **Unvalidated research hypothesis** (G3) |
| Seeded simulator with relation/context ground truth | Adaptation of common practice; contribution is the ground-truth design (G1) |
| Cross-domain reuse of the same core | **Unvalidated research hypothesis** (G5) |

Nothing here is described as original until section G is passed.

## D. Differentiation from the closest existing methods

| Method | What it does (verified) | How H1 would differ | Honest risk |
|---|---|---|---|
| GCAD (V1) | Mean causal pattern from normal training windows; score = deviation | Baseline conditioned on context; per-relation calibrated thresholds | Difference may be small or unnecessary; GCAD may already be robust to regime shifts (untested) |
| CHASM (V0) | Online change in transition dynamics via DMD eigenvalues | Relation-level localisation instead of a global dynamics signal; context | CHASM may localise better than I assume (not read in full) |
| Causal-RuLSIF (V0) | Change in causal mechanism, PCMCI + density ratio | Online, continuous values, context | Its scope is discrete-valued series per the text seen; extension may be easy for others |
| CANDI / CGSTA (V0) | Adapt to shift; stabilise dynamic graphs | Explicit context variables rather than implicit adaptation | Implicit adaptation may suffice |

## E. Evidence

Supporting the *negative* conclusion (prior art exists): `liu2025gcad`, `structuralcp2020`, `khamesi2026chasm`, `gao2024causalrulsif`, `asyncchangepoints2025`, `patent8645304`, `kim2026candi`, `cgsta2026`, `causalconstrained2026`.

Supporting the *evaluation gap* (G1): `wu2021flawed` (benchmark flaws), `schmidl2022comprehensive` (evaluation focuses on value-space anomalies, as seen). Not yet checked: `cheng2024causaltime`, TAB.

There are **no experiments by us yet**. No result in this repository supports any claim.

## F. Uncertainty (what remains unknown)

1. Whether closer prior art exists for G2/G3 (I have not read CHASM, CGSTA or CANDI beyond abstracts and snippets).
2. 16 of the 24 requested areas are unresearched and 8 only partly covered (`literature_review.md`, section 8).
3. Whether a simulator-trained method says anything about real data. Synthetic success is never evidence of real-world generalisation.
4. Whether a context-conditioned baseline needs a learned model at all; a simple regression on context may be enough, which would make H1 trivial rather than novel.
5. Patent landscape: one patent seen; no freedom-to-operate analysis, which needs a lawyer.

## G. Falsification criteria

All thresholds are placeholders to be fixed **before** running, in `docs/experiments/evaluation_protocol.md`, and registered with the seed and config hash.

| Hypothesis | Rejected if |
|---|---|
| H1 beats static relation baselines at regime changes | On the regime-change scenarios, H1 does not reduce false alarms per regime change by a pre-registered margin at equal detection delay and recall relative to a GCAD-style static baseline, over at least 20 seeds with confidence intervals |
| H1 needs its context conditioning | An ablation without context conditioning matches H1 within the margin |
| H1 needs a learned model | A rolling-correlation or simple VAR-coefficient change detector matches H1 within the margin |
| Calibration claim (G3) | Empirical false-alarm rate per relation deviates from the nominal level by more than a pre-registered tolerance under drift |
| C1 is useful | A trivial baseline (one-line statistic on marginals, as defined by `wu2021flawed`) solves the "relation change with unchanged marginals" scenarios; this means the scenarios are mis-designed |
| Universality (G5) | The same core configured (not retrained from scratch) for two other simulated domains loses more than a pre-registered fraction of in-domain performance, or needs domain-specific code in the core |
| Real-data relevance | Any positive synthetic result fails to hold on at least one public dataset with verified licensing |

If H1 and G5 are both rejected, the remaining contribution is C1 (benchmark). If C1 is also found redundant after reading CausalTime and TAB, the recommendation is to stop or pivot to a different direction rather than keep TSI alive.

## Universal-applicability check (preview; design-level, untested)

Brief asks for a test against three domains. This is a thought experiment about whether one representation *can* express all three; it demonstrates nothing yet.

| Concept | Smart city | Automotive | IT infrastructure |
|---|---|---|---|
| Entity (kind) | road segment, junction, sensor, district | ECU, battery pack, wheel, vehicle | service, host, container, queue |
| Numeric channel | vehicle count, PM2.5 | coolant temperature, voltage | CPU, latency, queue depth |
| State / categorical channel | signal phase | gear, drive mode | deployment version, health state |
| Event | incident report | diagnostic trouble code | error log line, restart |
| Known relation | road adjacency | wiring / CAN topology | service call graph |
| Latent relation | spill-over congestion | battery-to-ECU load coupling | cache dependency |
| Context | weather, time of day | ambient temperature, load | traffic level, release window |

**Shared (design hypothesis):** the skeleton *entity, observation (channel, value, quality), event, relation (possibly time-varying), context*; windowing; scoring; calibration; evaluation.
**Domain-specific:** channel semantics and units, plausible bounds, topology source, event vocabularies, what counts as a fault, actionability, latency and safety constraints.
**Needs configuration:** window lengths, sampling/irregularity handling, which channels are context.
**Needs domain-specific learning:** the dynamics model weights; thresholds; any label-dependent calibration.
**Probably cannot be generalised:** learned dynamics across domains without adaptation, fault definitions, regulatory requirements.

**Design consequence, following your point about "device":** the core should not contain `Device`, `Telemetry` or `MetricDefinition`. Use `Entity(kind)`, `Observation`, and a `ChannelSpec(value_type, optional unit/bounds)` where units and physical bounds are optional metadata supplied by profile adapters. "Device" becomes one entity kind in the IoT profile. This is design guidance; whether the representation actually supports the method across domains is what experiment E5 must show.
