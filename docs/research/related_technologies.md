# Related technologies: maturity, reuse, and relevance to TSI

Status: Phase 2, 2026-11-14. Maturity ratings are **my judgement** from general knowledge plus the verified papers in `literature_review.md`; they are not a systematic survey. The "Evidence" column says what I actually verified; "none yet" means the rating is unsupported by this review and must be treated as a prior to check in Phase 2b.

Maturity scale: **Mature** (widely deployed, stable libraries), **Established research** (many papers, uneven software), **Emerging** (fast-moving, results not settled), **Speculative**.

| Technology | Maturity (judgement) | Evidence in this review | What TSI could reuse | Main limitation relevant to TSI |
|---|---|---|---|---|
| Statistical baselines (z-score, EWMA, seasonal naive, ARIMA/ETS) | Mature | `zeng2022linear` (simple models vs complex, forecasting) | As mandatory baselines | Univariate; no relational view |
| Isolation Forest, One-Class SVM | Mature | none yet | Baselines (scikit-learn) | Ignore temporal order unless windowed |
| Time-series foundation models | Emerging | Chronos, MOMENT (V1) | Zero-shot forecast/imputation baselines; embeddings | Per-series focus (unverified); cost; no relation model (unverified) |
| Deep multivariate anomaly detection | Established research | GCAD (V1), GDN, TranAD (V0) | Comparators; windowing practices | Evaluation unreliability (`wu2021flawed`) |
| Graph neural networks for time series | Established research | survey (V0) | Message passing over entity graphs | Learned graphs can be unstable (CGSTA abstract, V0) |
| Causal discovery for time series (PCMCI, neural Granger) | Established research | PCMCI (V1), neural Granger (V0) | Structure estimation baselines | Scale, assumptions (stationarity, no hidden confounders) |
| Relational inference (NRI) | Established research | NRI (V1) | Latent-graph dynamics idea | Needs checking for time-varying structure |
| Change-point detection (univariate) | Mature | none directly (NAB lists a Bayesian changepoint detector among bundled methods) | Baselines | Mostly marginal changes |
| Dependence/structure change detection | Established research | five lines, V0 (section 5 of review) | Direct comparators | Static normal pattern in at least GCAD |
| Concept drift detection and adaptation | Mature (classical), Emerging (deep) | none yet | Drift detectors as baselines | Not researched |
| Conformal prediction under shift | Established research | ACI (V1) | Calibration wrapper | Guarantees are about prediction sets, not edges |
| Bayesian / probabilistic forecasting | Mature to Established | Chronos is probabilistic (V1) | Uncertainty from forecasts | Calibration often poor in practice (unverified) |
| State-space models, switching models | Mature (classical), Emerging (deep) | none yet | Regime modelling | Not researched |
| System identification, SINDy-style methods | Mature (classical) | none yet | Interpretable dynamics when physics known | Not researched |
| Continual learning / catastrophic forgetting | Established research | none yet | Possibly needed for adaptation | Not researched |
| Temporal point processes / event models | Established research | none yet | Event streams (logs, DTCs) | Not researched |
| Digital twins | Mature as engineering practice, loosely defined as science | none yet | Simulation-based what-if | Not researched; term is vague |
| World models (RL) | Emerging | none yet | Probably out of scope initially | Not researched |
| Temporal knowledge graphs | Established research | none yet | Relation-over-time representations | Not researched |
| Neuro-symbolic approaches | Emerging | none yet | Explanations, constraints | Not researched |
| Predictive maintenance (RUL, C-MAPSS style) | Mature as an application area | none yet | Public datasets for later validation | Domain-specific labels |
| Reinforcement learning for control | Established research | none yet | Out of scope for a monitoring core | Not researched |

## Reading guide

1. **Mature items** (statistical baselines, Isolation Forest, scikit-learn) cost almost nothing and set the bar. They are mandatory comparators, not optional extras.
2. **Established research items** with open source code (PCMCI, graph-based detectors) are candidates to *wrap* behind a port rather than reimplement.
3. **Emerging items** (foundation models, test-time adaptation) change monthly. A research core should depend on them only through replaceable adapters.

## What is not claimed

- No rating above is a performance claim. None of these methods has been run by us.
- Library names are deliberately not asserted here; choosing libraries comes after the verification queue in the roadmap, because versions and licences must be checked first.
