# Research roadmap

Status: Phase 2, 2026-11-14. Realistic for a small team. Every stage ends with a **decision gate**; failing a gate changes the plan instead of being worked around.

## Stage 2b: finish the verification (about 1 to 2 weeks of part-time reading)

**Status 2026-11-14: gate-critical part done; see `stage_2b_report.md`. Gate result: drop C1 as a contribution, keep H1 only as an empirical question, G5 remains open. The rest of the queue below is still unverified.**

Goal: close the 18 unresearched areas enough to know whether the architecture in Phase 3 rests on solid ground.

**Verification queue.** Titles below are *recalled from memory and unverified*. Each must be searched and its metadata confirmed before it enters `papers.bib`. A recalled title that cannot be verified is dropped.

| Area | Candidates to verify (recalled, unverified) |
|---|---|
| Foundation models | TimesFM (decoder-only forecasting); TimeGPT; recent critiques of foundation models for anomaly detection |
| State-space / switching | S4 and Mamba; recurrent switching linear dynamical systems |
| Dynamic graphs | Temporal Graph Networks; surveys on dynamic graph representation learning |
| Spatiotemporal | DCRNN, Graph WaveNet, STGCN |
| Representation learning | TS2Vec; PatchTST; TimesNet |
| Change/drift | Bayesian online changepoint detection; ADWIN; Gama et al. and Lu et al. concept drift reviews |
| Continual learning | Elastic weight consolidation; a continual-learning survey |
| Uncertainty | Deep ensembles; calibration of modern networks; EnbPI for time-series conformal |
| System identification / SciML | SINDy; neural ODEs; Koopman-based embeddings |
| Events | Neural Hawkes process; a neural temporal point-process survey |
| World models / RL | World Models (Ha & Schmidhuber); Dreamer family |
| Digital twins | A rigorous definition/survey, not marketing material |
| Predictive maintenance | NASA C-MAPSS description paper |
| Benchmarks | UCR anomaly archive details; TSB-UAD; TAB; read CausalTime fully |
| Closest prior art | Read in full: CHASM, Causal-RuLSIF, CGSTA, CANDI, causally-constrained forecasting; search "online false discovery rate" with graph change; check for any benchmark with relation-level ground truth |

**Gate 2b.** Does any paper already deliver (a) a benchmark with relation-change ground truth and context, or (b) a method that conditions relation baselines on observed context with calibrated per-relation scores? If (a) and (b) both yes: stop and recommend a different direction. If only (a): drop C1, keep H1 if still plausible. If only (b): keep C1 only. If neither: proceed.

## Stage 3: technology definition and architecture decision (after 2b)

- Decide: retain, redefine (proposed in `novelty_assessment.md`, section C) or replace TSI.
- ADRs: technology definition; core data model (`Entity`, `Observation`, `ChannelSpec`, `Relation`, `Context`, `Event`); module boundaries derived from the chosen mechanism (see `foundation_audit.md`, 4.8).
- Also in this stage, with your approval: the `uv` migration (lockfile, dependency groups, `uv run`).

## Stage 4: smallest meaningful prototype (research core, in memory, no database)

Essential:
- Seeded simulator (coupled entities, optional topology, context variables, drift, regime change, missingness, outages) with separate ground-truth output.
- Evaluation harness: delay, false alarms per regime change, localisation, calibration. Ground truth only in the evaluator.
- Baselines: z-score / EWMA / seasonal naive; Isolation Forest; rolling-correlation change detector; VAR/Granger-coefficient deviation; (optionally) a foundation-model forecaster as a residual-based detector.

Not in this stage: API, Postgres, durable messaging, deep learning dependencies, UI.

## Experiments

| ID | Question | Method | Pass condition (pre-registered in `docs/experiments/evaluation_protocol.md`) |
|---|---|---|---|
| E0 | Do the harness and simulator work and stay leak-free? | Golden-hash determinism; shuffled-ID leakage test; trivial-baseline check per `wu2021flawed` | Same seed gives identical data; labels not predictable from metadata |
| E1 | Are the baselines adequate on value anomalies? | Baselines on point/level-shift scenarios | Sanity check only |
| E2 | Can any baseline detect *relationship change with unchanged marginals*? Which fails at regime change? | Scenarios S-rel and S-regime; static vs context-conditioned relation baselines | Hypothesis H1 criteria in `novelty_assessment.md`, section G |
| E3 | Robustness to missing data and outages | Vary missingness; compare degradation | Pre-registered tolerance |
| E4 | Is the calibration claim true under drift? | Empirical false-alarm rate vs nominal | Pre-registered tolerance |
| E5 | Does the same core run on three simulated domain profiles without code changes in the core? | City, automotive, IT profiles as configuration | No domain code in core; performance loss within tolerance |
| E6 | Does anything survive on public data? | Public datasets after licence check; UCR archive; NAB scoring | Only after E2 to E5 pass; synthetic success is never proof of real-world generalisation |

**Gate 4.** After E2: if a simple baseline matches H1, record the negative result in `docs/research/` and stop claiming a mechanism. After E5: if universality fails, restrict the claim to the domains where it held.

## Public datasets (licensing unverified, do not depend on them early)

| Dataset | What I verified | Open question |
|---|---|---|
| Numenta Anomaly Benchmark | Paper and 58-file corpus description | Data/code licence |
| UCR Time Series Anomaly Archive | Introduced by `wu2021flawed` | Download terms |
| SWaT, SMD, SMAP, MSL, PSM | Used in `liu2025gcad` | Access terms (SWaT access may require a request; unverified) |
| NASA prognostics (C-MAPSS) | Not verified | Terms and structure |

## Open-source and commercial path (preliminary, no licence chosen)

Keep the core domain-independent; keep domain profiles as adapters. Licence selection needs a short ADR comparing permissive (for example Apache-2.0) with copyleft options and their patent and contribution implications. I am not a lawyer; this needs legal review, particularly given the patent found (`patent8645304`). No licence is recommended yet.

## Decisions needed from you (updated after Stage 2b)

Approved earlier: Stage 2b, the narrowed working definition, and the `uv` migration at the start of Stage 3.
Open: choose option A, B or C in `stage_2b_report.md`, section 6. Stage 3 starts only after that choice.
