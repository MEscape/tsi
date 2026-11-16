# Core mechanisms (design for the smallest prototype)

Status: design proposal, 2026-11-14. Nothing implemented. Component classes follow the master
brief: **Reuse** (established technology), **Adapt** (adaptation of an existing method),
**Hypothesis** (unvalidated). No component is classed as an original invention.

## Pipeline

```
observations ──> windows ──> expectation per channel ──> relation score ──> calibration ──> decision + explanation
 (batch, UTC)   (+ context)   (baselines, M0)           (M1 to M3)         (online)        (which relations, how sure)
```

## Stages

| # | Stage | What it does | Class | Evidence |
|---|---|---|---|---|
| 1 | Input | `ObservationBatch` of numeric, categorical and event channels; optional declared relations (ADR-0008) | Reuse | design only |
| 2 | Windowing | Fixed or sliding windows aligned across channels, with context channels attached; missing values kept explicit | Reuse | standard practice |
| 3 | Marginal expectation (M0) | z-score, EWMA, seasonal-naive, Isolation Forest on single channels | Reuse | `zeng2022linear` argues for strong simple baselines |
| 4 | Relation statistic (M1) | Rolling correlation or mutual-information change between channel pairs | Reuse | baseline |
| 5 | Predictive-dependence (M2) | VAR or Granger-style coefficient per pair against a *static* normal pattern | Adapt (GCAD, `liu2025gcad`, uses a gradient-based variant with a static normal pattern) | V1 |
| 6 | Context-conditioned relation baseline (M3, **H1**) | Expected pair statistic predicted from observed context; deviation measured against that expectation | **Hypothesis**; nearby prior art: rSLDS (V1), regime-segmented bounds (V0) | V0/V1 |
| 7 | Calibration | Online threshold adaptation toward a target false-alarm rate | Adapt (`gibbs2021aci`; related conformal anomaly scores, V0) | V1/V0 |
| 8 | Decision and explanation | Ranked list of relations whose calibrated score exceeds the threshold, with the context in force | Reuse (idea), design new | design only |
| 9 | Optional comparators via ports | PCMCI-based structure estimate; foundation-model residual detector; CHASM-style detector | Reuse | `runge2019pcmci`, `goswami2024moment`, V0 |

## Essential vs optional
- **Essential:** stages 1 to 8 with M0, M1, M2 as baselines and M3 as the single candidate.
- **Optional extensions (postponed):** stage 9 comparators, learned dynamics models, adaptation
  strategies beyond online calibration, any persistence or API.

## Learning from new observations
Only two adaptive elements in the first prototype: online baseline statistics and online threshold
calibration. Continual representation learning is out of scope until RQ1 shows a need.

## Uncertainty
Reported per relation as a calibrated alarm decision at a stated target false-alarm rate. Whether
calibration holds under drift is experiment E4. Probabilistic forecasting intervals are not part of
the first prototype.

## What generalises across domains, and what does not (hypotheses for E5)
Shared: windowing, M0 to M3 mechanics, calibration, evaluation. Domain-specific and supplied by a
profile: channel semantics, which channels are context, declared topology, event vocabulary, the
definition of a fault. Not expected to transfer without adaptation: tuned thresholds, learned
dynamics weights, labels.

## Evaluation hooks
Every stage exposes its score so that ablations are possible: M3 without context (reduces to M2),
M2 versus M1, with and without calibration. Ground truth is visible only to the evaluator
(foundation audit 3.3, 4.7).
