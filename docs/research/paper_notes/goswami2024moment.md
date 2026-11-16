# MOMENT: A Family of Open Time-series Foundation Models

| Field | Value |
|---|---|
| Authors | Mononito Goswami, Konrad Szafer, Arjun Choudhry, Yifu Cai, Shuo Li, Artur Dubrawski |
| Year | 2024 |
| Venue / repository | ICML 2024 (per arXiv comment); arXiv:2402.03885 |
| Verified link | https://arxiv.org/abs/2402.03885 |
| Verification | V1 (metadata seen in this session) |

**Main contribution.** Open pre-trained transformer family for general time-series analysis, with a compiled public corpus (Time-series Pile) and a benchmark for limited-supervision settings.

**Technical approach.** Patch-based transformers pre-trained with masked time-series prediction; evaluated on forecasting, classification, anomaly detection and imputation. Paper CC BY 4.0; model licence not verified.

**Limitations (as stated, or my judgement where marked).** Not read in full; does not claim to model relations between series (judgement from abstract-level reading).

**Relevance to TSI.** A cross-domain baseline any universality claim must be compared with; also shows that open corpora and weights exist.

**What we can learn or implement.** Use as an optional zero-shot residual-based detector baseline via an adapter. Check weight licence first.

*Paraphrased; no text reproduced. Facts are limited to what the source pages showed. Anything not read in full is marked as such.*
