# TSI literature review (Phase 2, partial and verified)

Status: first pass, 2026-11-14. **This review is deliberately narrower than the 24 areas in the brief.** I verified a core set of papers one at a time against arXiv, publisher or institutional pages and wrote only what those pages support. Areas I have not verified yet are listed explicitly in section 8, not filled in from memory.

## 0. Conventions

| Tag | Meaning |
|---|---|
| **V1** | Metadata and the cited claim were seen on the paper, publisher or arXiv page in this session |
| **V0** | The paper exists (seen in a search result or in a V1 paper's reference list), but its details are not independently checked |
| **[Fact]** | Stated by the cited source |
| **[Judgement]** | My reading; could be wrong |
| **[Hypothesis]** | Needs an experiment |

Keys such as `wu2021flawed` refer to `papers.bib`. Quotes are avoided; findings are paraphrased.

## 1. Evidence about evaluation (the most decision-relevant finding)

- **Many public anomaly benchmarks are unreliable.** `wu2021flawed` (V1) argue that popular benchmark datasets (they name Yahoo, Numenta and NASA sets) suffer from triviality, unrealistic anomaly density, mislabeled ground truth and run-to-failure bias. They define "trivial" as solvable with one line of standard-library code and propose the UCR Time Series Anomaly Archive. [Fact] Consequence for TSI: an impressive score on these datasets would prove little. [Judgement]
- **Large comparisons exist and should be reused.** `schmidl2022comprehensive` (V1) classify 158 techniques and evaluate 71 re-implemented algorithms on roughly 970 datasets (the paper text says 976; the authors' site elsewhere says 967). Their summary findings include that anomalies in periodic series are easier to detect than in non-periodic ones, and that univariate series are on average easier than multivariate. [Fact, from the authors' site] `wenig2022timeeval` provides the benchmarking toolkit. Consequence: we do not need to build a generic anomaly-detection benchmark; we need the part that existing ones lack (see `research_gaps.md`, G1). [Judgement]
- **Streaming-aware scoring exists.** `lavin2015nab` (V1) propose NAB, a scoring scheme that rewards early detection and penalises false alarms on streaming data, with a corpus of 58 files per the repository README (seen on a fork). Data licence not verified.
- **Simple baselines can beat sophisticated models.** `zeng2022linear` (V1) show a one-layer linear model outperforming recent Transformer forecasters on nine datasets and urge the same scrutiny for other time-series tasks such as anomaly detection. [Fact] This sets a discipline for TSI: always include linear and statistical baselines. Note this is a forecasting result; it does not by itself show linear models win at anomaly detection.

## 2. Foundation models for time series

- `ansari2024chronos` (V1) tokenise scaled, quantised values and train language-model architectures on them; they report evaluation on 42 datasets and zero-shot forecasting that beats task-specific and classical baselines in their experiments. One third-party summary describes it as focused on univariate series; I have not confirmed that in the paper text.
- `goswami2024moment` (V1; ICML 2024 per the arXiv comment) pre-train patch-based transformers with a masked-prediction objective on a compiled public corpus ("Time-series Pile") and evaluate across forecasting, classification, anomaly detection and imputation, with models and data on Hugging Face.
- `moirai2024`, `laglama2023`, `timer2024` (V0): titles confirmed. From an aggregator summary, Moirai's corpus has about 27B observations in nine domains and it unifies forecasting, imputation and anomaly detection.

**What this means for TSI [Judgement]:** cross-domain pre-trained models exist and are open. They address transfer of *marginal temporal patterns*, mostly per series. I found no evidence in what I read that they model changing *relationships between entities* or quantify uncertainty about relationships. That absence is not verified (I have not read these papers in full), so it is a question for Phase 2b, not a conclusion. They are the baseline any "universal" claim must be compared with.

## 3. Multivariate and graph-based anomaly detection

- `deng2021gdn` (V0) is described in GCAD's related work as a pioneer of learning a graph over sensors from embedding similarity, then detecting from prediction error; GCAD notes it learns a fixed graph.
- `liu2025gcad` (V1; AAAI 2025): trains a predictor on normal data, derives a Granger-causality matrix per window from network gradients, sparsifies it, and scores anomalies by deviation from an average "normal" causal pattern. Evaluated on SWaT, SMD, MSL, SMAP and PSM against six baselines with AUROC/AUPRC. Self-reported limitation: only pairwise relations, no multi-variable interactions. [Fact] Observations about its design [Judgement]: the normal causal pattern is a single average from training windows, so a legitimate change of operating regime would presumably deviate from it too. I have not tested this; it is the basis of hypothesis H1.
- Related, V0: `zhang2024gscmad` (graph-structure-change anomaly detection, IEEE TII 2024), `qiu2012grangerad` (earlier Granger-causality anomaly detection, linear), `tuli2022tranad`, plus surveys `darban2024tsad` and `jin2024gnnts`.
- In the results table of `liu2025gcad`, the Anomaly Transformer baseline scores between about 0.18 and 0.54 AUROC across the five datasets (near or below chance). I note this only as a reminder that a baseline's reported numbers differ greatly between papers and must be re-run under one protocol before being trusted.

## 4. Relationships, interaction inference and causal discovery

- `runge2019pcmci` (V1; Science Advances 2019, CC BY 4.0): combines conditional-independence tests (linear or nonlinear) with a causal-discovery algorithm for large time-series datasets; validated on climate, human-heart and synthetic data. Mature and widely used in earth sciences. [Fact on the paper; "widely used" is my recollection, unverified]
- `kipf2018nri` (V1; ICML 2018): a VAE whose latent code is the interaction graph, with a graph-neural-network decoder; recovers ground-truth interactions in simulated physical systems and finds structure in motion-capture and sports-tracking data. I have not verified how it treats time-varying graphs.
- `tank2021neuralgranger` and `cheng2024causaltime` (V0): neural Granger causality and a benchmark of realistically generated series for causal discovery. CausalTime's coverage of non-stationary structure is unchecked.
- Takeaway: relationship inference from time series is a mature research field with open benchmarks and tools. TSI should reuse it, not reinvent it. [Judgement]

## 5. Change detection in dependence structure (closest prior art)

Searching for "detect changes in the dependency structure of multivariate time series" returned several distinct lines of work. All V0 unless noted; titles and the snippets seen:

- `structuralcp2020`: online "structural change-point" detection for high-dimensional streams, where a structural change means a change in the linear relationship among dimensions. Its introduction states that online structural change detection is less explored than mean/variance change detection (as of 2020).
- `khamesi2026chasm` (2026 preprint): online detection of changes in transition dynamics via eigenvalues of a recursively estimated DMD operator; motivated by cross-variable dependence changes being subtler than marginal shifts.
- `gao2024causalrulsif`: change points in causal mechanisms by combining PCMCI with a density-ratio estimator, on discrete-valued series, validated on synthetic data.
- `asyncchangepoints2025`: Bayesian asynchronous change points with dependence between series.
- `patent8645304`: a patent on Markov-switching VAR for structural change in causal dependency. Relevant for prior art and possible freedom-to-operate review by a lawyer.
- GCAD (above) detects anomalies as deviations in Granger-causal pattern.

**Conclusion for novelty [Judgement, medium confidence]:** "detect when the relationship structure of a monitored system changes" is not a new idea; at least five independent method families exist. Any TSI claim must be narrower than that.

## 6. Regimes, context and adaptation

- `gibbs2021aci` (V1, arXiv): online adaptation of conformal prediction sets using a simple update of the miscoverage level; long-run coverage is guaranteed without assumptions on the data distribution, as a wrapper around any black-box predictor; tested on two real datasets. [Fact] A mature, cheap ingredient for calibrated uncertainty under shift. Guarantees concern prediction *sets for a target*; extending them to relation-level claims is not something I verified exists. [Hypothesis]
- `kim2026candi`, `cgsta2026`, `causalconstrained2026` (V0, 2026 preprints): test-time adaptation under distribution shift for multivariate anomaly detection; graph-contrast with stability anchors to curb false alarms from noisy dynamic graphs; causally guided forecasting-based detection that conditions on parents. `gupta2013context` (V0): combining logs with metrics as context. Plus a regime-aware thresholding preprint seen in results. Together: handling regime change and false alarms is an active line. [Fact on existence; coverage not assessed in depth]

## 7. What the evidence supports so far

1. Most single capabilities in the TSI brief exist: cross-domain pre-trained forecasters, graph-based multivariate detection, causal discovery for time series, dependence-change detection, online calibration under shift. [Fact, per sources above]
2. Evaluation practice is a known weakness of the field, with strong, citable warnings. [Fact]
3. I have not found a single verified system that does everything in the brief. I have also not exhaustively searched, so I **cannot** claim the combination does not exist. [Fact / honest limit]

## 8. Coverage status of the 24 requested areas

| # | Area | Verified in this review | Status |
|---|---|---|---|
| 1 | Time-series foundation models | Chronos, MOMENT (V1); Moirai, Lag-Llama, Timer (V0) | partial |
| 2 | Temporal representation learning | none | **not researched** |
| 3 | Spatiotemporal ML | surveys only (V0) | **not researched** |
| 4 | Dynamic graph neural networks | survey (V0) | **not researched** |
| 5 | Temporal knowledge graphs | none | **not researched** |
| 6 | Causal discovery / inference | PCMCI, NRI (V1); neural Granger, CausalTime (V0) | partial |
| 7 | System identification | none | **not researched** |
| 8 | Complex systems modelling | none | **not researched** |
| 9 | Multivariate anomaly detection | GCAD (V1) plus V0 set | partial |
| 10 | Predictive maintenance | none | **not researched** |
| 11 | Continual / online learning | none (ACI is calibration, not continual learning) | **not researched** |
| 12 | Concept drift | Gama et al. survey, BOCPD (V1, Stage 2b) | partial |
| 13 | World models | none | **not researched** |
| 14 | State-space models | recurrent switching LDS (V1, Stage 2b) | partial |
| 15 | Bayesian inference, uncertainty | ACI (V1) | partial |
| 16 | Multimodal sensor fusion | Gupta 2013 (V0, logs+metrics) | **not researched** |
| 17 | Event-based intelligence | none | **not researched** |
| 18 | Digital twins | none | **not researched** |
| 19 | Scientific ML | none | **not researched** |
| 20 | Neuro-symbolic | none | **not researched** |
| 21 | Temporal reasoning | none | **not researched** |
| 22 | Cross-domain transfer | foundation models only | partial |
| 23 | Self-supervised learning for sensors | MOMENT (masked pre-training) | partial |
| 24 | Reinforcement learning for dynamic systems | none | **not researched** |

The "not researched" rows are scheduled in `research_roadmap.md` (Phase 2b). Several of them (continual learning, state-space and switching models, dynamic graphs, system identification) matter for the proposed mechanism, so I would not finalise the architecture before they are checked.

## 9. Limits of this review

- Selection is driven by my searches; a different search could surface closer prior art.
- I read abstracts, introductions or full texts selectively; I did not reproduce any result.
- 2026 preprints are unreviewed. I treat them as evidence that the topic is active, not as established findings.
- No licence was verified for any dataset or model weights.

## 10. Stage 2b additions (see `stage_2b_report.md`)

- **Concept drift.** `gama2014conceptdrift` (V1) defines concept drift as a change over time in the relation between inputs and target in online supervised learning, and surveys detection and adaptation methods. `adams2007bocpd` (V1) gives an online run-length posterior for changepoints, assuming independent parameters across segments. Both are mature building blocks for baselines.
- **Regime switching.** `linderman2017rslds` (V1) models time series as switching between linear dynamical modes and lets the switching depend on observations, latent states or exogenous inputs; it handles missing data in the Bayesian treatment. This is direct prior art for context-dependent regimes.
- **Benchmarks for causal structure.** `cheng2024causaltime` (now V1) plus several 2025/2026 generators (V0) with ground-truth graphs, some with regime-switching and structural breaks. See `stage_2b_report.md`, section 1.
- **Conformal anomaly detection.** Two 2026 works (V0) give false-alarm-rate control for anomaly scores under shift; the calibration ingredient is therefore not novel.
- **Coverage update.** 8 of 24 areas partly covered; 16 not researched.
