# Benchmark strategy

Status: draft v0.1, 2026-11-14. Consistent with ADR-0007, ADR-0009 and `docs/research/research_roadmap.md`.
Licences and access terms below are **not verified** unless stated; verification is a task before any
dataset is used.

## 1. Principles
1. The first prototype depends on **no external dataset** (synthetic only).
2. A stage is entered only when the previous stage's exit criterion is met.
3. Synthetic performance is never presented as evidence of real-world generalisation.
4. Public benchmarks are treated critically: `wu2021flawed` documents triviality, label problems and
   unrealistic anomaly density in several popular ones, so every dataset is reported with its
   label provenance and a trivial-baseline result.
5. Public multivariate datasets rarely carry **relation-level** labels. On them RQ1 and RQ2 cannot be
   confirmed by labels; only alarm-level metrics and plausibility checks apply. This limit is stated
   in every result that uses them.

## 2. Stages

| Stage | Data | Question | Entry | Exit criterion | Claims allowed |
|---|---|---|---|---|---|
| 1 Synthetic controlled | Our simulator, fixed seeds | Do the mechanisms work when the truth is known? (E0 to E5) | Harness and baselines tested | Pre-registered criteria evaluated, all runs reported | "On these simulated scenarios, X" |
| 2 Public benchmarks | Univariate and multivariate labelled sets | Does anything survive off-simulator? (E6) | Stage 1 positive on E2 | Alarm-level results with trivial-baseline comparison | "On dataset D under label contract L" |
| 3 Cross-dataset | Train or configure on one, test on another | Is behaviour stable across datasets? | Stage 2 done for two datasets | Pre-registered tolerance | Limited, per dataset pair |
| 4 Cross-domain | Datasets from different domains, same core configured only | RQ2 on real data | Stage 3 done | Pre-registered tolerance | "Transfer between A and B" |
| 5 Real-world | Partner or own data, unlabelled or partly labelled | Operational usefulness | Stage 4 done, data agreement | Review with domain experts | Case-study level only |

## 3. Candidate public datasets (all to be verified before use)

| Dataset | Verified so far | Open before use |
|---|---|---|
| Numenta Anomaly Benchmark | Paper (ICMLA 2015); corpus of 58 files per repository description; streaming scoring that rewards early detection | Data and code licence; label quality (criticised in `wu2021flawed`) |
| UCR Time Series Anomaly Archive | Introduced by `wu2021flawed` as a response to flawed benchmarks | Download terms; univariate only |
| SMD, SMAP, MSL, PSM (multivariate) | Used in `liu2025gcad` (SMD from `su2019omnianomaly`, SMAP and MSL from `hundman2018smapmsl`) | Licences; label provenance; known benchmark caveats |
| SWaT (water treatment testbed) | Paper cited in `liu2025gcad` | Access terms (may require a request) |
| TimeEval datasets and algorithms | Paper and toolkit; supporting repository listed as MIT-licensed; paper CC BY-NC-ND 4.0 | Licences of the underlying datasets, which are separate |
| CausalTime generator | Paper (ICLR 2024); open source per the paper | Licence; whether its output suits regime-change scenarios |
| NASA C-MAPSS | Not verified | Existence and terms of the repository, structure |

## 4. Comparators and baselines

| ID | Method | Class | Purpose |
|---|---|---|---|
| M0 | z-score and EWMA per channel; seasonal-naive residual | Reuse | Marginal sanity baseline; must fail on pure relation changes |
| M0b | Isolation Forest on window features | Reuse | Standard multivariate baseline |
| M1 | Rolling correlation change per pair | Reuse | Simplest relation detector |
| M2 | Static VAR or Granger-style coefficient deviation | Adapt (idea of `liu2025gcad`) | Main baseline for H1 |
| M3 | Context-conditioned relation baseline | Hypothesis | Candidate under test |
| X1 (optional) | Foundation-model residual detector (for example `goswami2024moment`, `ansari2024chronos`) | Reuse | Cross-domain reference; weight licences first |
| X2 (optional) | PCMCI-based structure change | Reuse (`runge2019pcmci`) | Structure-estimation reference |
| X3 (optional) | Re-implementations of closer methods (CHASM-style, GCAD) | Reuse or adapt | Only if licences and effort permit; otherwise state they were not run |

Rule: if a closer method was not run, no result may imply superiority over it.

## 5. Costs and robustness reported with every result
Wall-clock time and peak memory per 10,000 rows; accuracy at 0, 10, 25 and 40 percent missingness;
performance with and without declared topology.

## 6. Reuse before building
Check TimeEval and the published generators (CausalTime and the 2025/2026 preprints in
`docs/research/stage_2b_report.md`) for code that can be wrapped, after verifying licences.
