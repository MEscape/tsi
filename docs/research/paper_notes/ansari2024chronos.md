# Chronos: Learning the Language of Time Series

| Field | Value |
|---|---|
| Authors | Abdul Fatir Ansari, Lorenzo Stella, Caner Turkmen and 15 others |
| Year | 2024 |
| Venue / repository | arXiv:2403.07815 (peer-reviewed venue not verified) |
| Verified link | https://arxiv.org/abs/2403.07815 |
| Verification | V1 (metadata seen in this session) |

**Main contribution.** Pre-trained probabilistic forecasting models obtained by tokenising scaled, quantised values and training language-model architectures on them.

**Technical approach.** Scaling and quantisation into a fixed vocabulary; T5-family models (20M to 710M parameters per a third-party summary); synthetic data from TSMixup and Gaussian-process KernelSynth; evaluated on 42 datasets, in-domain and zero-shot.

**Limitations (as stated, or my judgement where marked).** A third-party summary describes it as univariate and ignoring covariates; not confirmed in the paper text.

**Relevance to TSI.** Zero-shot forecaster usable as a baseline; its synthetic-data generators are relevant to our simulator design.

**What we can learn or implement.** Study KernelSynth for generating diverse base signals. Consider Chronos residuals as a baseline detector.

*Paraphrased; no text reproduced. Facts are limited to what the source pages showed. Anything not read in full is marked as such.*
