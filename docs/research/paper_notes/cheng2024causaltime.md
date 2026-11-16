# CausalTime: Realistically Generated Time-series for Benchmarking of Causal Discovery

| Field | Value |
|---|---|
| Authors | Yuxiao Cheng, Ziqian Wang, Tingxiong Xiao, Qin Zhong, Jinli Suo, Kunlun He |
| Year | 2024 |
| Venue / repository | ICLR 2024; arXiv:2310.01753 |
| Verified link | https://arxiv.org/abs/2310.01753 |
| Verification | V1 (metadata seen in this session) |

**Main contribution.** A pipeline that generates time series resembling real data together with a unique ground-truth causal graph, for benchmarking time-series causal discovery; open source with a web interface.

**Technical approach.** Fits neural networks to real series, extracts a hypothesised causal graph by importance analysis or prior knowledge, derives the ground truth by splitting the model into causal, residual and noise terms, and generates data from the fitted model. Benchmarks existing algorithms.

**Limitations (as stated, or my judgement where marked).** The graph is a constructed ground truth, not discovered truth (authors say so). In the parts seen, one static graph per dataset; time-varying structure not addressed (judgement from abstract and introduction).

**Relevance to TSI.** Closest verified benchmark for relation ground truth; shows the evaluation gap is smaller than first assumed (see stage_2b_report.md).

**What we can learn or implement.** Reuse the idea of deriving ground truth from the generating model; check its licence and generator before building our own.

*Paraphrased; no text reproduced. Facts limited to what the source pages showed.*
