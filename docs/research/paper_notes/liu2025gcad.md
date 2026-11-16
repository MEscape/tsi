# GCAD: Anomaly Detection in Multivariate Time Series from the Perspective of Granger Causality

| Field | Value |
|---|---|
| Authors | Zehao Liu, Mengzhou Gao, Pengfei Jiao |
| Year | 2025 |
| Venue / repository | AAAI 2025 (per paper copyright line); arXiv:2501.13493 |
| Verified link | https://arxiv.org/pdf/2501.13493 |
| Verification | V1 (metadata seen in this session) |

**Main contribution.** Detects anomalies as deviations of dynamically estimated Granger-causality graphs from a typical normal pattern, using gradients of a deep predictor trained on normal data.

**Technical approach.** Mixer-style predictor; per-window causality matrix from gradients integrated over the lag window; symmetry-based sparsification; score combines causal-pattern and temporal-pattern deviation. Evaluated on SWaT, SMD, MSL, SMAP and PSM against six baselines, using AUROC and AUPRC, averaged over 10 runs.

**Limitations (as stated, or my judgement where marked).** Self-reported: only pairwise relations, no multi-variable interactions. Judgement: one average normal pattern from training windows may misfire at legitimate regime changes (untested; basis of hypothesis H1).

**Relevance to TSI.** Closest verified comparator for TSI's relation-aware detection. Its authors claim to be first to combine deep models with Granger causality for anomaly detection; that is their claim, not verified by us.

**What we can learn or implement.** Implement a simplified static-pattern relation-deviation baseline and compare against a context-conditioned variant. Its reference list is a useful map of the multivariate literature (several entries taken as V0).

*Paraphrased; no text reproduced. Facts are limited to what the source pages showed. Anything not read in full is marked as such.*
