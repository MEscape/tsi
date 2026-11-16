# Stage 2b report: gate-critical prior-art checks and gate decision

Status: 2026-11-14. Scope: the checks that decide whether the two candidate contributions from `novelty_assessment.md` survive. This is **not** the full verification of all remaining areas (section 5).

Tags as in `literature_review.md`: **V1** verified on the paper or publisher page; **V0** existence seen in a search result or reference list only; **[Judgement]** my reading.

## 1. Question (a): does a benchmark with relation-level ground truth already exist?

Candidate contribution C1 was a seeded generator whose ground truth includes the coupling graph, structural-change times and context.

Findings:

| Resource | What it provides (as seen) | Level |
|---|---|---|
| CausalTime (ICLR 2024) | Realistic series with a unique ground-truth causal graph per dataset; no time-varying structure seen in abstract or introduction | V1 |
| CauseMe | Cited in a 2026 preprint as a benchmark with ground-truth graphs, observational data only | V0 |
| TimeGraph (2025) | Known-graph synthetic data with nonlinearity, trends, seasonality, irregular sampling, structured missingness, latent confounders (per a third-party summary) | V0 |
| CausalTimePrior (2026 preprint) | Temporal structural causal models with **regime-switching and Markov-driven structural breaks**, plus interventions | V0 |
| DoTime (2026 preprint) | Temporal SCM generator with a known changepoint and regime switching | V0 |
| DTCD / Composable Causality (2026 preprint) | Generator with ground-truth contemporaneous and lagged adjacency matrices | V0 |
| CausalRivers (2025) | Real river-station data with constructed ground-truth graphs | V0 |

**Result.** Generators with ground-truth graphs and known structural breaks exist, at least as research preprints. The graph-plus-change-time part of C1 is therefore not new. I did not find an *anomaly-detection-oriented* protocol that adds labels distinguishing fault from legitimate regime shift, delay and false-alarms-per-regime-change metrics, relation-level localisation scoring and observation-process faults together. [Judgement: this absence is plausible but not proven, since the search was one pass.] Such a protocol would be a design choice layered on existing generators, not a standalone technical contribution.

## 2. Question (b): does a method with context-conditioned relation baselines and calibrated scores already exist?

Candidate contribution H1: relation baselines conditioned on observed context, with online-calibrated per-relation deviation scores.

I did not find one paper that does exactly this. Every ingredient, however, has prior art:

| Ingredient | Prior art | Level |
|---|---|---|
| Regime-dependent dynamics where switching depends on observations or exogenous inputs | Recurrent switching linear dynamical systems (AISTATS 2017) | V1 |
| Online changepoint detection, run-length posterior | Bayesian online changepoint detection (2007) | V1 |
| Relation-deviation as anomaly score from a static normal pattern | GCAD (AAAI 2025) | V1 |
| Dependence-structure change detection | Five families (`literature_review.md`, section 5) | V0 |
| Forecasting-based detection constrained by causal parents | "Causally-constrained probabilistic forecasting" (2026) | V0 |
| Per-regime segments with false-alarm-controlled bounds | Segmented confidence sequences (2025) | V0 |
| Conformal anomaly scores interpretable as false-alarm rates under shift | Adaptive conformal anomaly detection with foundation models (2026); conformal anomaly detection for industrial CPS (2026) | V0 |
| Online-adaptive conformal calibration | ACI | V1 |

**Result.** H1 is a combination of existing ideas. Your brief states that combining established techniques is not innovation by itself, and I agree. What remains is an *empirical question*: does conditioning relation baselines on context measurably reduce false alarms at regime changes versus the same detector without it? That is worth testing because it is cheap and informative, but it must not be described as a novel mechanism unless the experiment shows a clear and surprising effect, which is unlikely to be a publishable "technology" on its own.

## 3. Question (G5): does cross-domain transfer of relation-change detectors already exist?

- A 2026 preprint (V0) reports that naive zero-shot use of a univariate foundation model is unsuitable for multivariate anomaly detection but promising for change-point detection. Its authors also state that current benchmarks show limited benefit from cross-channel modelling, a caution for any relation-centred claim.
- A 2026 preprint (V0, PTCD) pre-trains a causal-discovery model that runs zero-shot on unseen series, so transfer of *structure estimation* has prior art.
- CausalTimePrior (V0) targets pre-training causal foundation models on synthetic data.
- I did not find work on transferring detectors of *relation change* across domains without retraining. That does not prove absence (one search pass). The nearest results are adjacent, not equivalent.

**Result.** G5 stays open but narrowed: it is the only gap where I found no direct occupant. It is also the hardest to demonstrate and the most likely to fail, so it should be tested early and cheaply rather than assumed.

## 4. Gate decision (rule from `research_roadmap.md`)

| Gate condition | Outcome |
|---|---|
| (a) relation-level benchmark exists | Largely yes at the generator level; the detection-protocol layer is not covered but is incremental |
| (b) context-conditioned relation baselines with calibrated scores exist | Not as a single method; all ingredients exist |

By the pre-agreed rule: **drop C1 as a contribution claim** (keep a simulator as an engineering need, reusing published generators where their licences allow) and **keep H1 only as an empirical question, not a novelty claim.**

**Overall: no defensible novel technical contribution has been identified.** I recommend not claiming any. TSI would be, at present, an engineering and evaluation project whose value depends on what the experiments show.

## 5. What Stage 2b did not complete

The following from the verification queue are **not** verified yet: TimesFM (seen only as a univariate pre-trained model in one preprint snippet), S4/Mamba, temporal graph networks, spatiotemporal GNNs (DCRNN, Graph WaveNet, STGCN), TS2Vec, PatchTST, TimesNet, ADWIN, continual learning (elastic weight consolidation and surveys), SINDy/neural ODEs/Koopman, neural point processes, deep ensembles and calibration, world models, digital-twin definitions, C-MAPSS, UCR archive details, TSB-UAD, TAB, and the in-depth reading of CHASM, CGSTA, CANDI and Causal-RuLSIF. I stopped because they do not change the gate outcome above; they would matter only if the project goes on and an architecture decision depends on them. They remain in the queue and I will verify each before relying on it.

Coverage now: 8 of 24 areas partly covered (added concept drift via BOCPD and Gama, state-space/switching via rSLDS), 16 not researched.

## 6. Options and recommendation

**A. Continue as an honest engineering-and-evaluation framework (my recommendation).** Build the smallest in-memory research core with a leak-free simulator, strong baselines, the universal entity/observation/relation/context representation and an evaluation harness. Treat H1 and G5 as pre-registered experiments. Publish results including negative ones. Make no novelty claim in documentation or README until a result supports it.
- Why: low cost, produces reusable assets (the clean core and harness), tests the one open gap (G5), and fits an open-source or licensable base without overclaiming.
- Risk: the result may be "context conditioning does not help" and "transfer fails"; then the product value is the harness and the discipline, not an algorithm.

**B. Stop or pivot.** If a novel *technology* is a hard requirement, the evidence so far does not support one in this direction. A pivot would need a fresh gap search in a different area (candidates not yet researched: heterogeneous event-plus-metric cores (G4), continual relational learning (G6)).

**C. Keep the original broad definition.** Not recommended: it is indefensible against the prior art above.

## 7. Next actions if you choose A

1. Phase 3 (technology definition): ADRs for the narrowed definition (renamed honestly as a framework), the universal data model (`Entity`, `Observation`, `ChannelSpec`, `Relation`, `Context`, `Event`) and module boundaries derived from the method.
2. `uv` migration (already approved): lockfile, dependency groups, `uv run`, a superseding ADR for the pip decision.
3. Phase 4 prototype exactly as in `research_roadmap.md`, with E0 and E2 first.
