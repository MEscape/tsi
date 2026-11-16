# Research gaps (candidate, with evidence for and against)

Status: Phase 2, 2026-11-14. Every gap below is a **hypothesis about the literature**, not an established fact. Each lists the evidence seen for it, the evidence against it (prior art that may close it), and a cheap way to check. Because the survey is partial (see `literature_review.md`, section 8), a gap can disappear on closer reading.

## G1. No benchmark scores relation-level change with full ground truth

**Claim.** Existing anomaly benchmarks label *anomalous points or intervals* in value space. A benchmark in which the ground truth is *which relationship changed, when, and whether the change was a fault or a legitimate operating-condition shift*, with marginals deliberately unchanged, is not (to my knowledge) standard.

**For.** `wu2021flawed` document label quality and triviality problems in popular benchmarks; `schmidl2022comprehensive` evaluate value-space anomalies. The structure-change papers I saw (section 5 of the review) validate on their own synthetic data or on datasets whose labels are about anomalous intervals, not changed relations. [Judgement from abstracts/snippets]

**Against.** `cheng2024causaltime` (CausalTime) may cover causal-structure ground truth; its handling of change over time is unchecked. Papers seen in 2026 may have introduced such benchmarks. "TAB" (title seen in a citation list) may be relevant.

**Check.** Read CausalTime, TimeEval's dataset generators, and TAB. Time-box: one day.

**If true, TSI contribution is** an evaluation protocol plus a seeded generator, which also directly serves the project's need for synthetic ground truth. Low algorithmic risk, real value, modest novelty (benchmarks are legitimate contributions but not "technology").

## G2. Separating relationship *faults* from legitimate regime changes

**Claim.** When a monitored system changes operating regime (load, weather, mode), its inter-variable relationships legitimately change. A detector that measures deviation from one averaged "normal" relationship pattern may raise false alarms at regime changes, or may be disabled during them.

**For.** `liu2025gcad` builds one mean causal pattern from training windows. [Fact on design; the false-alarm consequence is my inference, untested.] Several 2026 preprints exist because of exactly this class of problem (distribution shift false positives, unstable dynamic graphs). One adaptive-threshold preprint suggests suspending anomaly decisions on regime change.

**Against.** This is an active area: `kim2026candi` (test-time adaptation), `cgsta2026` (stability anchors), `causalconstrained2026`, `gupta2013context` (context from logs), regime-aware thresholds. Conditioning relation baselines on *observed* context may already exist under another name.

**Check.** Targeted search on "context-conditioned" or "mixture of regimes" dependency models, then a direct experiment (E2 in the roadmap): GCAD-style static pattern vs a context-conditioned pattern on a simulator with regime changes.

## G3. Calibrated uncertainty about *relations*, not just forecasts

**Claim.** We can put calibrated prediction intervals on forecasts (`gibbs2021aci`), but reporting "this edge changed with confidence c" with a stated error rate, online, is less covered.

**For.** The conformal paper's guarantee is about prediction sets for a target variable; PCMCI gives significance tests per link but under stationarity-type assumptions. [Judgement; I did not verify that no one has extended conformal ideas to graph edges.]

**Against.** Likely partial prior art in statistics (multiple testing on graph edges, online FDR control) that I have not searched.

**Check.** Search "online false discovery rate" plus "graph change" and "conformal graph". Not yet done.

## G4. One representation for scalar series, categorical states and discrete events

**Claim.** Foundation models target regularly sampled numeric series; logs, diagnostic codes and signal phases are events. A single core that ingests both without per-domain feature engineering is unusual.

**For.** The foundation models I verified are described in terms of numeric series and patches. `gupta2013context` shows the logs-plus-metrics idea predates this by a decade, so it is not new in itself.

**Against.** Temporal point-process models are a mature separate field (not researched yet). Multimodal fusion is also unresearched.

**Check.** Phase 2b areas 16 and 17.

## G5. Cross-domain transfer of *structure-change* detectors

**Claim.** Pre-trained forecasting models transfer across domains. Whether a detector for relationship change transfers across domains without retraining is unknown.

**For.** `ansari2024chronos` and `goswami2024moment` show cross-domain transfer for forecasting and related tasks. No evidence seen for structure-change transfer.

**Against.** None seen, but also no search yet. Negative results may simply not be published.

**Check.** Only testable experimentally, after E2. This is the claim most likely to fail (cross-domain universality is the hardest part of the brief).

## G6. Adaptation without forgetting for relational models

**Claim.** Continual adaptation of relation models to new regimes while retaining old ones is not settled.

**Status.** **Not researched.** I include it only because the brief names it. I would not build anything for it until G2 shows a need.

## Summary

| Gap | Prior art risk | Value if real | Testable early? |
|---|---|---|---|
| G1 benchmark with relation ground truth | Medium | High and low risk | Yes |
| G2 fault vs regime change | High | Medium | Yes |
| G3 relation-level calibration | Unknown | Medium | Partly |
| G4 unified scalar + event core | Medium | Medium | Partly |
| G5 cross-domain transfer of structure detectors | Unknown | High | Only after G2 |
| G6 continual relational learning | Unknown | Unknown | Not now |

A gap that survives literature checks and a simple-baseline comparison is a candidate contribution. A gap that fails either is dropped and recorded here.

## Stage 2b status update (2026-11-14; details in `stage_2b_report.md`)

| Gap | Updated assessment |
|---|---|
| G1 | **Largely pre-empted at generator level** (graph plus structural-break generators exist, V0 preprints). Only a detection-protocol layer remains; treat as engineering, not contribution. |
| G2 | **Not found as a single method; every ingredient has prior art** (rSLDS V1, segmented confidence sequences V0, causally-constrained forecasting V0). Keep only as an empirical question. |
| G3 | **Weakened.** Conformal calibration of anomaly scores under shift exists (V0 x2). Per-relation calibration remains unsearched in depth. |
| G4 | Not researched further. |
| G5 | **Still open but narrowed.** Transfer of structure *estimation* has prior art (PTCD, V0); transfer of relation-*change* detection not found. Hardest to demonstrate. |
| G6 | Not researched. |

## Stage 2c status update (2026-11-15; details in `prior_art_deep_read.md`)
- **G2** (fault versus regime change): closer prior art found (DMD with control; mechanism-level localisation in Causal-RuLSIF). Treat as an empirical comparison, not a novelty gap.
- **G1** and **G3**: unchanged. **G5**: still the only gap without a direct occupant; untested.
