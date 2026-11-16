# Are Transformers Effective for Time Series Forecasting?

| Field | Value |
|---|---|
| Authors | Ailing Zeng, Muxi Chen, Lei Zhang, Qiang Xu |
| Year | 2022 |
| Venue / repository | arXiv:2205.13504 (peer-reviewed venue not verified) |
| Verified link | https://arxiv.org/abs/2205.13504 |
| Verification | V1 (metadata seen in this session) |

**Main contribution.** Shows that simple one-layer linear models (LTSF-Linear, including DLinear) outperform several Transformer-based long-term forecasters on nine real datasets.

**Technical approach.** Direct multi-step forecasting with linear layers and a trend/remainder decomposition; ablations on input length, ordering and positional encoding.

**Limitations (as stated, or my judgement where marked).** Forecasting only; does not show linear models win at anomaly detection, although the authors suggest re-examining that.

**Relevance to TSI.** Sets the baseline discipline for TSI: simple statistical and linear models are always included and must be beaten.

**What we can learn or implement.** Include a DLinear-style forecaster and residual-based scoring as a baseline.

*Paraphrased; no text reproduced. Facts are limited to what the source pages showed. Anything not read in full is marked as such.*
