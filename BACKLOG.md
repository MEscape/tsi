# TSI backlog

Last updated: 2026-11-30. Owner: project owner. Maintained by hand; every item has an ID so it can be
referenced from ADRs, commits and results.

## How to read this file

- **Priority:** P0 = do next; P1 = soon, after the P0 items; P2 = later, when its dependency or trigger
  exists; P3 = maybe, only if something changes.
- **Size:** S = half a day or less; M = one to two days; L = three to five days; XL = more than a week.
- **deps:** IDs that must be finished first. "owner" means a decision only the project owner can make.
- **Definition of done**
  - *Code:* ruff, format, mypy (strict), import-linter and pytest pass through `uv run --locked`; new
    logic has tests that can fail (for core logic, checked by at least one deliberately broken variant);
    architecture rules still hold.
  - *Experiment:* protocol (or a dated amendment) committed **before** the run; manifest with code
    revision and `uv.lock` hash; results document that states what the numbers do not show.
  - *Research:* every cited paper verified on its own page and tagged V1 or V0 in `docs/research/papers.bib`;
    reading depth stated.
  - *Architecture change:* an ADR first (status proposed, then accepted by the owner).
- **Rules of this project** (from the master brief): no unsupported novelty claims; synthetic results are
  never evidence of real-world performance; negative results are recorded as carefully as positive ones;
  no infrastructure without a demonstrated requirement.

## 1. State of the project (2026-11-30)

| Area | State |
|---|---|
| Direction | TSI is an experimental research framework for relation-aware change detection (ADR-0007). **No novelty claim.** Value lies in the harness, comparison and cross-domain test. |
| Architecture | Modular monolith; modules `simulation`, `detection`, `evaluation`, `profiles` (`generic`, `smart-city`, `automotive`, `it-infra`); shared vocabulary `Entity`, `Channel`, `Relation`, `ObservationBatch`; boundaries enforced by architecture tests and `import-linter` (ADR-0002, 0009 to 0011). |
| Simulator | Scenarios `S0`, `S1`, `S1b` (lagged coupling), `S2` (abrupt + gradual transitions), `S3a`/`S3b` (crash-free, mode-balanced, relative faults), `S4` (gradual drift), `S5` (observation faults separate from system anomalies), `S6` (MAR & burst missingness), and `C0`/`C1` (mode-faithful clean calibration with `ctx.mode`). |
| Detectors | `M0`, `M1`, `M2`, `M2r`, `VARX` (exogenous control), candidate `M3` (mode-conditioned, variance-normalized, ADR-0014), plus online ACI threshold calibration (`OnlineCalibratedDetector`). Pairwise-complete NaN-robust correlation and per-target VAR(1) fallback. |
| Evaluation | Exact score-level descending interval-sweep threshold selection, event-level precision/F1 (Protocol A6), `FAR-RC`, `ARL0`/`ARL1`, `calibration_error`, paired bootstrap CI utilities (`stats.py`), classifier-based metadata & context leakage checks (`leakage.py`). |
| Results so far | **E0/E0b/E1 (A6):** PASS (`M1` S1 recall corrected `0.433 -> 0.967`, `M2r 1.000`, all at exact `1.00` FAR). **E2:** ADR-0013 leakage PASS (`0.514`); **RQ1b** SUPPORTED (`105.9%` gain lost); **RQ3** SUPPORTED (`M3` beats `M1`, `M2`, `M2r`, `VARX` on F1, CI > 0); **RQ1** FAR-RC cut **93.7%** (`0.178` vs `2.800`) and recall `0.983` vs `1.000`, but delay criterion failed (`107` vs `52` because static detectors are in permanent false-alarm state during mode 1, earning `delay = 0` on mode-1 faults -> Gate 4 `STOP_OR_REFRAME` recorded honestly). **E3:** SUPPORTED (`F1(25%)/F1(0%) = 1.000`). **E4:** REJECTED on S4's short 130-eval-step clean prefix (`err = 0.923`; passes on 3,000-step drifting stream). **E5 (RQ2):** SUPPORTED across all 3 domains with zero core changes (`smart-city 0.883`, `automotive 1.002`, `it-infra 0.898`). |
| Tests | 334 unit + architecture tests pass; `ruff`, `ruff format --check`, `mypy --strict` (incl. `experiments/`), `import-linter` all green. |

### Known caveats (keep visible)
1. S1 couples channels **contemporaneously** only. Lag-based detectors cannot see it by construction (ADR-0012).
2. Operating thresholds in experiments are chosen with ground-truth knowledge ("oracle matched FAR", protocol A1). Not deployable.
3. E0b passed at its limit and is consistent with chance level; the registered criterion is weak.
4. M1 is noisy because seasonal components create spurious correlations inside short windows.
5. The seasonal-naive variant of M0 is not implemented (protocol lists it).
6. Golden hashes depend on the NumPy version in `uv.lock`.
7. PowerShell scripts and the PostgreSQL integration test have never been run.
8. The project directory is not a git repository; manifests record "unversioned".
9. Seeds 1 to 10 of S1 were seen in exploration before amendment A1.
10. Several 2026 papers are preprints; reading depth varies (see `prior_art_deep_read.md`).

## 2. Recommended order for the next weeks

1. **L-01, L-31** read ODMDwC fully and the multimode monitoring reviews (L-29 showed the field already covers H1's idea).
2. **E-01, E-02** run the scripts that have never been run (needs Windows and Docker; V-01 is done).
3. ~~S-01, S-02, D-01, V-03, S-22, V-18~~ done (the calibrated operating point exists; the oracle one makes FAR-RC meaningless).
4. **D-02a** design note for M3, then **D-02** M3; **D-03** VARX is a secondary comparator.
5. **V-05** experiment E2 with pre-registered criteria; then **X-01** (Gate 4: continue, reframe or stop).

---

## 3. Epic A: Scenario simulation (`S-`)

- [x] **S-01** (P0, M, deps: ADR-0013 accepted) Context channels and `ContextSpec`. *Done when:* simulator emits a categorical context channel with role `context`; per-mode correlation structures and optional mean shifts; tests for per-mode marginals, determinism, golden hash, seed independence. **Done 2026-11-15.** Context channel and modes; ADR-0013.
- [x] **S-02** (P0, M, deps: S-01) Scenarios S2 (regime schedule only) and S3a/S3b (faults in stable regimes / starting within W after a regime change); `RegimeChange` in ground truth, never merged with faults. *Done when:* ground truth consistency tests as for S1. **Done 2026-11-15.** S2, S3a, S3b with `RegimeChange` ground truth.
- [ ] **S-03** (P1, S, deps: S-01) Trivial-baseline check for S2: with per-mode mean shifts, quantify how much single-channel detectors fire at regime changes; keep the scenario informative (analogue of E0b).
- [x] **S-22** (P0, S, deps: S-01) Clean stationary calibration scenarios C0 (mode-0 structure) and C1 (mode-1 structure), no faults, no regime changes, seeds 101 to 110 (protocol A5b). **Done 2026-11-15.** `c0_clean`, `c1_clean`.
- [ ] **S-04** (P1, M, deps: —) S1b: **lagged coupling** (cross-lag coefficients, optionally directed) with ground truth of lag and direction. Needed for fair comparison with Granger-type and spectral detectors (A3c).
- [ ] **S-05** (P1, M, deps: —) S4: gradual drift of a coupling (ramp with onset and end), ground truth with both times.
- [ ] **S-06** (P1, M, deps: —) S5: observation-process faults (stuck sensor, offset, communication outage), labelled separately from system anomalies (ADR-0002); outages as MISSING cells.
- [ ] **S-07** (P1, M, deps: S-06) S6: missingness at random and in bursts (0, 10, 25, 40 percent); invariants (NaN iff MISSING) preserved; must not correlate with faults unless a scenario says so.
- [ ] **S-08** (P2, M, deps: —) Non-Gaussian noise (Student-t, Laplace) as an option; compare with the noise families used in the literature (CHASM).
- [ ] **S-09** (P2, M, deps: —) Richer topologies (chain, star, tree, dense blocks) with a helper that guarantees a valid correlation matrix by construction.
- [ ] **S-10** (P2, M, deps: —) Seasonality variants: per-channel amplitude drift, several periods, weekly plus daily.
- [ ] **S-11** (P2, L, deps: S-04) Nonlinear lagged directed coupling generator with a ground-truth directed graph (cf. CausalTime); evaluates structure-aware detectors.
- [ ] **S-12** (P2, M, deps: —) Event channels (counts) driven by latent state, to exercise `ValueType.EVENT`.
- [ ] **S-13** (P2, M, deps: —) Categorical channels (small state machines) to exercise `ValueType.CATEGORICAL`.
- [ ] **S-14** (P2, S, deps: —) Irregular timestamps (jitter, gaps) through the batch contract.
- [ ] **S-15** (P2, M, deps: U-01) Domain-flavoured scenario fragments owned by profiles (city traffic to air quality with lag; automotive battery to ECU load; IT call-latency propagation).
- [ ] **S-16** (P3, L, deps: B-licences) Evaluate reuse of published generators (CausalTime, TimeGraph, DoTime, CausalTimePrior) after a licence check; adapt rather than rewrite where possible.
- [ ] **S-17** (P2, S, deps: —) Scenario registry with family names and versions included in the spec hash.
- [ ] **S-18** (P2, S, deps: —) Measure generator speed at 10^6 steps; vectorise the AR loop only if needed and without a new dependency.
- [ ] **S-19** (P1, S, deps: —) Document the golden-hash update procedure for lock changes (what to inspect before updating).
- [ ] **S-20** (P3, M, deps: U-09) Hierarchical entities (`part_of`) in the simulator.
- [x] **S-21** (P1, M, deps: S-01) Gradual mode transitions in S2 (ramps between mode structures), since transition phases are a known difficulty in multimode monitoring. **Done 2026-11-15.** Gradual transitions via `transition_steps`.

## 4. Epic B: Detectors (`D-`)

- [x] **D-01** (P0, L, deps: ADR-0013 accepted) Role-aware detectors: `DetectorFactory` takes channel declarations; base class splits signal and context columns; alarms only over signals. Update all baselines, tests, runner, leakage check. **Done 2026-11-15.** Role-aware detectors; factories take channel declarations.
- [ ] **D-02a** (P0, S, deps: —) **Design note for M3** (ADR): where per-mode references come from. A causal detector cannot know a mode's reference before it has seen the mode, so M3 needs either historical clean data per mode (consistent with calibration on C0 and C1, protocol A5b) or an assumption that the first visit is fault-free. Decide, state the assumption, and check that it does not leak ground truth.
- [ ] **D-02** (P0, L, deps: D-01, D-02a, L-01, L-31) **M3**: streaming, relation-level, mode-aware baseline in `detection.candidates` (per-mode static reference when the mode is observed; see `prior_art_deep_read.md`, L-29). Design note first. Must be compared with the strongest static baseline (A2, A3). Not a novelty claim.
- [ ] **D-21** (P1, M, deps: D-02, L-31) Unknown-mode variant: identify the mode from the data (mixture model or clustering) instead of reading it from a context channel; compare with the observed-mode variant.
- [ ] **D-03** (P1, M, deps: D-01) VARX static comparator (context as exogenous input). *Note:* a static model fitted on the start of a run sees only mode 0, so its context coefficient is not identified; expect it to behave like M2r on correlation changes and to help only with mean shifts. Keep as a comparator for the ODMDwC idea, do not expect it to solve S2.
- [ ] **D-04** (P1, M, deps: —) M0 seasonal-naive residual variant (protocol baseline list).
- [ ] **D-05** (P1, M, deps: —) Further single-channel baselines: robust z (median/MAD), CUSUM, Page-Hinkley.
- [ ] **D-06** (P1, M, deps: owner dependency decision) M0b Isolation Forest on window features (adds scikit-learn; ADR and an optional dependency group).
- [ ] **D-07** (P1, L, deps: S-04, owner dependency decision) CHASM-like spectral monitor (recursive least squares, leading eigenvalues, alignment, complex MEWMA). Expected blind on S1; evaluate on S1b. Needs an assignment solver (decide: scipy or a small own implementation).
- [ ] **D-08** (P2, L, deps: L-05) GCAD-style comparator: a linear stand-in documented as such, or the real method if code and licence allow (needs a deep-learning dependency; ADR first).
- [ ] **D-09** (P2, M, deps: licence check) PCMCI-based structure-change comparator through a port (tigramite or similar).
- [ ] **D-10** (P2, M, deps: licence check) Foundation-model residual detector adapter (MOMENT, Chronos) in an optional dependency group; weights licence first.
- [ ] **D-11** (P2, M, deps: —) Bayesian online changepoint baseline on residuals and relation statistics.
- [ ] **D-12** (P2, M, deps: —) M1 improvements: Fisher-z scaling, autocorrelation-corrected effective sample size, window and stride sensitivity.
- [ ] **D-13** (P2, M, deps: S-07) NaN-robust pairwise-complete correlation in M1 and M2 (rows with any NaN are dropped today).
- [ ] **D-14** (P2, M, deps: —) M2 variants: higher VAR order, ridge sensitivity, slow re-estimation of the reference after verified-normal periods.
- [ ] **D-15** (P2, S, deps: —) Option to emit all pair scores (not only above `report_threshold`) for ROC-style analysis.
- [ ] **D-16** (P2, M, deps: D-02) Explanation contract: ranked relations plus the context in force (`core_mechanisms.md`, stage 8).
- [ ] **D-17** (P3, L, deps: D-02) Online adaptation strategies (forgetting, slow reference updates) for M2 and M3.
- [ ] **D-18** (P3, L, deps: D-02 result, owner) Learned relation model only if the linear M3 shows a need; ADR for the deep-learning dependency.
- [ ] **D-19** (P2, S, deps: —) Streaming benchmarks: rows per second and memory per detector (protocol section 5).
- [ ] **D-20** (P2, M, deps: —) Detector registry and a typed configuration schema; canonical config hashing.

## 5. Epic C: Calibration and uncertainty (`C-`)

- [ ] **C-01** (P1, M, deps: D-01) Online threshold calibration (adaptive conformal style, `gibbs2021aci`) as a stage in `detection`; tests on synthetic score streams with known drift.
- [ ] **C-02** (P1, M, deps: C-01) Per-relation calibrated alarm level targeting a stated false-alarm rate on fault-free stretches (experiment E4).
- [ ] **C-03** (P2, M, deps: L-conformal) Conformal anomaly scores per relation, after reading the 2026 conformal anomaly detection preprints.
- [ ] **C-04** (P2, M, deps: L-24) Multiple-testing control across many pairs (false discovery rate); decide and test.
- [ ] **C-05** (P2, S, deps: C-02) Calibration error metric in `evaluation.domain` per protocol section 4.
- [ ] **C-06** (P3, M, deps: D-16) Uncertainty on localisation and explanations.
- [ ] **C-07** (P2, M, deps: C-02) Replace the oracle matched-false-alarm threshold in selected experiments by calibrated thresholds; report both side by side.

## 6. Epic D: Evaluation and protocol (`V-`)

- [x] **V-01** (done 2026-11-15, partially) `git init` and a first commit with a baseline tag. **History starts here**: earlier phases are one commit, so the timing of amendments A1 to A4 relative to the E0 run is documented in the protocol text but is not provable from history. From now on commit each amendment before the run it governs.
- [ ] **V-02** (P0, S, deps: owner) Revise the E0b criterion for future runs to "not distinguishable from chance", with the chance-level computation documented (amendment A4).
- [x] **V-03** (P0, M, deps: S-02) Implement FAR-RC (false alarms per regime change) and regime handling in `evaluation.domain`; hand-computed tests plus mutation check. **Done 2026-11-15.** FAR-RC in `evaluation.domain`, contracts and runner; degenerate at the oracle operating point (see V-18).
- [x] **V-18** (P0, M, deps: S-22) Calibrated operating point in `evaluation`: fix each detector's threshold on calibration runs (C0, and C1 for mode-aware detectors), apply it unchanged to evaluation seeds; oracle matched-FAR stays as a secondary report (protocol A5b). Hand-computed tests plus mutation check. **Done 2026-11-15.** `ExperimentRunner.calibrate` and `run_calibrated`; pooled `calibrate_threshold`; 7/7 mutations caught. Exploratory probe in protocol A5.
- [ ] **V-04** (P1, M, deps: —) ARL0 and ARL1 summaries (long fault-free runs; single-change runs) for comparability with the changepoint literature.
- [ ] **V-05** (P1, M, deps: D-02, D-03, V-03, S-02) Experiment E2: S2 and S3 with M2, M2r, VARX, M3; pre-registered decision rules implemented as code that writes a verdict file.
- [ ] **V-06** (P1, M, deps: S-07, C-02, U-06) Experiments E3 (missingness), E4 (calibration), E5 (three profiles) as scripts.
- [ ] **V-07** (P1, M, deps: S-06, S-07) Classifier-based metadata leakage test (AUROC below 0.55) replacing the structural check.
- [ ] **V-08** (P1, S, deps: —) Move bootstrap utilities from `experiments/e0_e1/run.py` into `evaluation.application` with tests.
- [ ] **V-09** (P2, M, deps: V-08) Paired comparison statistics (per-seed difference, confidence interval) as tested library code.
- [ ] **V-10** (P2, M, deps: —) Secondary point-wise metrics (AUROC, AUPRC) for comparison with the literature, clearly marked secondary, no point adjustment.
- [ ] **V-11** (P2, S, deps: —) Sensitivity analysis of tolerance W, merge gap and detector windows; one report.
- [ ] **V-12** (P2, M, deps: —) Results registry: manifest index, schema version, compare-runs tool.
- [ ] **V-13** (P2, S, deps: V-01) Record the hash of the protocol file in every manifest; fail the run if it differs from the committed tag.
- [ ] **V-14** (P1, S, deps: —) Add Python version and platform to manifests.
- [ ] **V-15** (P2, M, deps: —) Latency and chunk-size evaluation for streaming use.
- [ ] **V-16** (P2, S, deps: —) Results template that always includes: what is not shown, oracle-threshold caveat, seeds seen before registration.
- [ ] **V-17** (P3, M, deps: D-07) Evaluation convention for single-change methods (restart after detection) so spectral comparators are scored fairly on multi-event runs.

## 7. Epic E: Universality and profiles (`U-`)

- [ ] **U-01** (P1, M, deps: ADR) Profile framework in `profiles`: channel declarations, context designation, declared topology, validators; ADR for its contract.
- [ ] **U-02** (P1, M, deps: U-01) Generic profile (today's implicit default) with tests.
- [ ] **U-03** (P2, L, deps: U-01, S-15) Smart-city profile: sensors, road segments, weather as context.
- [ ] **U-04** (P2, L, deps: U-01, S-12) Automotive profile: ECU, battery, diagnostic trouble codes as event channels, ambient context.
- [ ] **U-05** (P2, L, deps: U-01, S-12) IT-infrastructure profile: services, hosts, call graph, release as context, log-template adapter outside the core.
- [ ] **U-06** (P2, M, deps: U-03, U-04, U-05) E5 harness: same core, configured only; the architecture tests are part of the experiment.
- [ ] **U-07** (P2, M, deps: U-01) Unit conversion and plausibility bounds as optional profile validators (what `MetricDefinition` used to do).
- [ ] **U-08** (P2, M, deps: owner dependency decision) File adapters (CSV, Parquet) to `ObservationBatch` with alignment and resampling.
- [ ] **U-09** (P3, M, deps: —) Hierarchy (`part_of`) and aggregation over children.
- [ ] **U-10** (P3, M, deps: S-12, S-13) `Window` type and mixed-type windowing (counts for events, last for categorical); ADR amendment because it enters the shared vocabulary.
- [ ] **U-11** (P3, L, deps: B-07) Real-data connectors, only after Stage 2.
- [ ] **U-12** (P2, S, deps: U-06) Living document of what could not be generalised, from E5.

## 8. Epic F: Literature and prior art (`L-`)

- [ ] **L-01** (P0, M, deps: —) Read ODMDwC (Wadinger et al.) in full; decide how much of H1 it covers; update `prior_art_deep_read.md`.
- [x] **L-29** (done 2026-11-15, search extracts only) Multimode process monitoring already covers the idea behind H1 (`prior_art_deep_read.md`). Follow-up: **L-31**.
- [ ] **L-31** (P1, M, deps: —) Read two multimode monitoring reviews and the correlation-monitoring (DISS-PVC-type) work in full; verify authors and venues; extract how transition phases and unknown modes are handled; decide what M3 should borrow.
- [ ] **L-02** (P1, M, deps: —) Read CGSTA in full.
- [ ] **L-03** (P1, M, deps: —) Read CANDI in full (method, benchmarks, adaptation variants).
- [ ] **L-04** (P1, M, deps: —) Read Causal-RuLSIF in full (assumptions), Tian and Safikhani (online VAR change detection), the multivariate singular spectrum analysis change-point method, CD-NOD.
- [ ] **L-05** (P1, M, deps: —) Read GCAD in full incl. appendix; code availability; datasets.
- [ ] **L-06** (P1, M, deps: —) Verify and read TimesFM, Moirai (authors, identifier), Lag-Llama, Timer; upgrade V0 to V1.
- [ ] **L-24** (P1, M, deps: —) Search online false discovery rate and graph change detection (gap G3).
- [ ] **L-28** (P1, S, deps: —) Check CausalTime and CauseMe scope for non-stationary structure.
- [ ] **L-30** (P1, S, deps: —) Convert remaining V0 bibliography entries to V1 progressively; drop those that cannot be verified.
- Unresearched areas, each: find two to four verified papers, write a paper note, add bibliography entries, update `related_technologies.md`.
  - [ ] **L-07** (P2, M) Temporal representation learning and self-supervised sensor learning (TS2Vec and relatives).
  - [ ] **L-08** (P2, M) Spatiotemporal graph neural networks (DCRNN, Graph WaveNet, STGCN).
  - [ ] **L-09** (P2, M) Dynamic graph neural networks (temporal graph networks, surveys).
  - [ ] **L-10** (P2, M) Temporal knowledge graphs.
  - [ ] **L-11** (P2, M) System identification, SINDy, neural ODEs, Koopman embeddings.
  - [ ] **L-12** (P3, M) Complex systems modelling.
  - [ ] **L-13** (P2, M) Predictive maintenance and the NASA C-MAPSS description.
  - [ ] **L-14** (P2, M) Continual learning and catastrophic forgetting.
  - [ ] **L-15** (P2, M) Concept drift detection in deep and online settings (ADWIN and relatives).
  - [ ] **L-16** (P3, M) World models.
  - [ ] **L-17** (P2, M) State-space models (S4, Mamba) and switching models beyond rSLDS.
  - [ ] **L-18** (P3, M) Multimodal sensor fusion.
  - [ ] **L-19** (P2, M) Event-based intelligence and neural temporal point processes.
  - [ ] **L-20** (P3, M) Digital twins (a rigorous definition, not marketing).
  - [ ] **L-21** (P3, M) Neuro-symbolic approaches and temporal reasoning.
  - [ ] **L-22** (P3, M) Reinforcement learning for dynamic systems (scope check only).
  - [ ] **L-23** (P2, M) Deep ensembles, calibration of networks, ensemble-based conformal prediction for time series.
  - [ ] **L-25** (P2, M) Benchmark papers: UCR archive details, TSB-UAD, TAB, TimeEval datasets.
- [ ] **L-26** (P2, M, deps: O-07) Patent landscape request to counsel (US 8,645,304 B2 seen).
- [ ] **L-27** (P2, S, deps: —) Repeat the prior-art search on a fixed cadence (the field moves monthly); record date and queries.

## 9. Epic G: Benchmarks and datasets (`B-`)

- [ ] **B-01** (P1, S, deps: —) Verify NAB licence and structure.
- [ ] **B-02** (P1, S, deps: —) UCR anomaly archive: download terms, structure, univariate limits.
- [ ] **B-03** (P1, S, deps: —) SMD, SMAP, MSL, PSM: licences, label provenance, known caveats.
- [ ] **B-04** (P1, S, deps: —) SWaT: access conditions.
- [ ] **B-05** (P2, S, deps: —) C-MAPSS: existence, terms, structure.
- [ ] **B-06** (P2, M, deps: —) TimeEval integration feasibility (toolkit licence versus dataset licences).
- [ ] **B-07** (P2, L, deps: V-05 positive, B-01..04) Stage 2 addendum: protocol for public data, alarm-level metrics only, trivial-baseline comparison, label provenance.
- [ ] **B-08** (P3, L, deps: B-07) Stage 3 and 4 designs: cross-dataset and cross-domain.
- [ ] **B-09** (P3, M, deps: —) Real-data partner discovery and a data agreement template (Stage 5).

## 10. Epic H: Software engineering (`E-`)

- [ ] **E-01** (P0, S, deps: Windows host) Run and fix `scripts/setup.ps1`, `check.ps1`, `db.ps1`.
- [ ] **E-02** (P0, S, deps: Docker) Run the PostgreSQL integration test; decide whether to keep it while persistence is postponed.
- [ ] **E-03** (P1, M, deps: V-01) Continuous integration on Linux and Windows: `uv sync --locked`, the same gates as `check.ps1`, cached environment.
- [ ] **E-04** (P1, S, deps: owner dependency decision) Coverage measurement and a policy for domain code.
- [ ] **E-05** (P1, S, deps: —) Pre-commit hooks (ruff, format) decision.
- [ ] **E-06** (P1, M, deps: —) Extend mypy to `experiments/` and check that `tests/` stay strictly typed.
- [ ] **E-07** (P1, M, deps: —) Architecture tests: detect dynamic imports (`importlib`, `__import__`) and star imports; decide whether `tests/` should be scanned.
- [ ] **E-08** (P1, M, deps: —) Event envelope and in-process dispatcher in `shared.application` per ADR-0010; events `ScenarioGenerated`, `AlarmRaised`, `ExperimentRunCompleted`; failure isolation tests.
- [ ] **E-09** (P2, S, deps: E-08) Structured logging wired into the runner and experiments (run and correlation ids).
- [ ] **E-10** (P2, M, deps: —) Command-line entry point for experiments through a `uv` script.
- [ ] **E-11** (P2, M, deps: owner dependency decision) Property-based tests for batch, window and metric invariants.
- [ ] **E-12** (P2, S, deps: —) Dependency hygiene: upgrade policy and vulnerability audit.
- [ ] **E-13** (P2, S, deps: —) Build backend decision (setuptools versus uv's own backend), as an ADR.
- [ ] **E-14** (P2, M, deps: O-01) Packaging for PyPI: name availability, metadata, extras, `py.typed`.
- [ ] **E-15** (P2, M, deps: —) Documentation site decision and API docs from docstrings.
- [ ] **E-16** (P2, S, deps: —) Retire `docs/architecture/overview.md` once the redesign documents are final.
- [ ] **E-17** (P2, S, deps: V-01) `.gitattributes` and line-ending policy (project is used on Windows).
- [ ] **E-18** (P2, M, deps: —) Test-suite speed: mark slow tests, consider parallel runs.
- [ ] **E-19** (P2, S, deps: —) Update `.env.example` and settings docs now that the database is optional.
- [ ] **E-20** (P3, L, deps: trigger: results need querying) Results persistence (SQLite or Parquet) behind a port.
- [ ] **E-21** (P3, L, deps: trigger: real users) REST API / service layer.
- [ ] **E-22** (P3, L, deps: trigger: persistent ingestion) Transactional outbox and durable messaging (ADR-0010 upgrade path).
- [ ] **E-23** (P2, S, deps: —) Cross-platform golden-hash check (Linux versus Windows).
- [ ] **E-24** (P2, M, deps: E-23) Decide the numerical-stability strategy if golden hashes differ across platforms (tolerance-based hashes).
- [ ] **E-25** (P2, S, deps: S-18, D-19) Measure before optimising the per-row Python loops; vectorise only with evidence.
- [ ] **E-26** (P2, S, deps: —) `ObservationBatch.slice` copies data; consider a safe view option.
- [ ] **E-27** (P2, M, deps: E-08) Typed event catalogue tests (schema versions, immutability).
- [ ] **E-28** (P2, M, deps: E-03) Routine mutation testing: scripted mutants for core logic in a nightly CI job, or adopt a tool.

## 11. Epic I: Open source and commercial future (`O-`)

- [ ] **O-01** (P1, M, deps: owner) Licence options ADR: permissive (MIT, Apache-2.0), weak copyleft (MPL-2.0), strong copyleft (AGPL), source-available; consequences for adoption, contributions, commercial use and IP. Needs legal review.
- [ ] **O-02** (P1, S, deps: O-01) `LICENSE`, `NOTICE`, generated third-party licence inventory from `uv.lock`.
- [ ] **O-03** (P2, S, deps: O-01) `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, templates.
- [ ] **O-04** (P2, S, deps: O-01) Contributor agreement approach (DCO versus CLA) as an ADR.
- [ ] **O-05** (P2, M, deps: O-01) Boundaries document: open core, optional extensions, profiles, enterprise, commercial integrations (brief section 11).
- [ ] **O-06** (P2, S, deps: —) Name and trademark collision check for "TSI" (legal).
- [ ] **O-07** (P2, M, deps: —) Freedom-to-operate review of the closest patents by counsel.
- [ ] **O-08** (P3, M, deps: V-05) README for outsiders: honest status, explicit non-claims, quick start.
- [ ] **O-09** (P3, M, deps: V-05) Example gallery and tutorials outside `src/`.
- [ ] **O-10** (P3, M, deps: external contributors) Governance: maintainers and decision process.
- [ ] **O-11** (P3, L, deps: real demand) Enterprise feature hypotheses (access control, audit, single sign-on). No work until demand exists.

## 12. Epic J: Decisions, gates and risks (`X-`)

- [ ] **X-01** (P1, S, deps: V-05) **Gate 4 after E2:** continue, reframe or stop. Rule from ADR-0007: if simple baselines match the candidate, record the negative result and stop describing a mechanism.
- [ ] **X-02** (P2, S, deps: V-06) Gate after E5: restrict the universality claim to the domains where it held.
- [ ] **X-03** (P1, S, deps: L-01, L-31) Re-assess novelty after each major research item; update `novelty_assessment.md`.
- [ ] **X-04** (P0, S, deps: owner) Open owner decisions: E0b criterion (V-02); licence (O-01); name (O-06); `profiles` as module now or inside `experiments/` until two profiles exist (ADR-0011 note); dependency groups for scikit-learn and others (D-06, D-07, E-04, E-11).
- [ ] **X-05** (P2, S, deps: —) Review this backlog monthly: close, split, re-prioritise; record the date at the top.

### Risks

| Risk | Likelihood (judgement) | Effect | Mitigation |
|---|---|---|---|
| H1 is covered by multimode monitoring and DMD-with-control (largely confirmed by L-29) | High (realised) | No mechanism claim | Frame RQ1 as confirmation; value in harness, comparison, RQ2 |
| Simple baselines match M3 | Medium | Candidate dropped | Pre-registered stop rule; keep harness and findings |
| Simulator results do not transfer | High | Claims limited to simulation | Stages 2 to 5; honest wording; E5 |
| Protocol thresholds judged arbitrary | Medium | Weaker credibility | Sensitivity analysis V-11; report all runs |
| Too much infrastructure before results | Medium | Wasted effort | Postponed items have explicit triggers (E-20 to E-22) |
| Small team overload | High | Slipped schedule | P0 list kept to five items; monthly review X-05 |
| Licence or patent surprises | Low to medium | Blocks release | O-01, O-07 early |
| Dependency or NumPy stream changes break golden hashes | Medium | Test failures | S-19, E-23, E-24 |

## 13. Epic K: Housekeeping and technical debt (`T-`)

- [ ] **T-01** (P2, S) ADR index document and status table.
- [ ] **T-02** (P2, S) ADR-0003: add a status note pointing to ADR-0010.
- [ ] **T-03** (P2, S) Check all links between documents; fix stale references.
- [ ] **T-04** (P2, S) Convention for `experiments/*/results/`: committed or generated; `.gitignore` entry.
- [ ] **T-05** (P2, S) Avoid duplicating result documents between `experiments/` and `docs/experiments/`; one source.
- [ ] **T-06** (P2, S) Guard against `bootstrap/wiring.py` growing into a service locator (size or review rule).
- [ ] **T-07** (P2, S) Remove or rework `tests/integration` once the database decision (E-02) is made.
- [ ] **T-08** (P3, S) README quick start verified on a clean machine (Windows).
- [ ] **T-09** (P2, S) Rename `docs/research/stage_2b_report.md` pointers when a consolidated research summary exists.
- [ ] **T-10** (P2, S) Tidy `docs/research/papers.bib` formatting and verify it compiles with a BibTeX tool.

## 14. Ideas parking lot (not commitments)

- Compare context conditioning with simply *excluding* alarms for a window after a known context change (a cheap rule that may beat any model).
- Treat regime identification as a latent-state problem (switching models) and use the regime posterior as context.
- Use the harness as a public benchmark service (only if the evaluation protocol proves useful to others).
- Evaluate "alarm explanation quality" with simple faithfulness tests on the simulator.
- Study sensitivity to the amount of clean training data for static references (how long must the normal period be?).
- Multi-change and overlapping-fault scenarios.
- Federated or privacy-preserving variants (only with a concrete use case).

## 15. Explicit non-goals (for now)

No chatbot, LLM wrapper, RAG framework, generic agent platform or dashboard (master brief). No Kafka,
RabbitMQ, Kubernetes or microservices without a demonstrated requirement. No claim of novelty,
universality or real-world performance before the corresponding experiment and a prior-art re-check.
