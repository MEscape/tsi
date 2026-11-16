# Anomaly Detection in Time Series: A Comprehensive Evaluation

| Field | Value |
|---|---|
| Authors | Sebastian Schmidl, Phillip Wenig, Thorsten Papenbrock |
| Year | 2022 |
| Venue / repository | PVLDB 15(9):1779-1797 (DOI 10.14778/3538598.3538602) |
| Verified link | https://www.vldb.org/pvldb/vol15/p1779-wenig.pdf |
| Verification | V1 (metadata seen in this session) |

**Main contribution.** Classifies 158 time-series anomaly-detection techniques and evaluates 71 re-implemented algorithms on roughly 970 datasets (976 in the paper text; 967 on the authors' site). Findings listed on the authors' site include that anomalies in periodic series are easier to detect than in non-periodic ones and that univariate is on average easier than multivariate.

**Technical approach.** Large-scale re-implementation and benchmarking with the TimeEval toolkit (companion paper, DOI 10.14778/3554821.3554873). Paper is CC BY-NC-ND 4.0; the supporting repository is listed as MIT.

**Limitations (as stated, or my judgement where marked).** Focus is anomalous points/subsequences in value space, not changes in relations (judgement from the abstract and site).

**Relevance to TSI.** Source of baseline choices and evaluation conventions; evidence that multivariate detection is harder, which motivates relation-aware methods but also demands strong baselines.

**What we can learn or implement.** Reuse TimeEval conventions and, where licences allow, its algorithm implementations as comparators instead of writing our own. Verify the toolkit's licence before depending on it.

*Paraphrased; no text reproduced. Facts are limited to what the source pages showed. Anything not read in full is marked as such.*
