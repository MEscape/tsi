# Current Time Series Anomaly Detection Benchmarks are Flawed and are Creating the Illusion of Progress

| Field | Value |
|---|---|
| Authors | Renjie Wu, Eamonn J. Keogh |
| Year | 2021 |
| Venue / repository | IEEE TKDE (DOI 10.1109/TKDE.2021.3112126); arXiv:2009.13807 |
| Verified link | https://arxiv.org/abs/2009.13807 |
| Verification | V1 (metadata seen in this session) |

**Main contribution.** Argues that popular anomaly-detection benchmarks (Yahoo, Numenta, NASA, among others) have four flaws: triviality, unrealistic anomaly density, mislabeled ground truth and run-to-failure bias. Introduces the UCR Time Series Anomaly Archive.

**Technical approach.** Defines a problem as trivial if a one-line standard-library expression solves it, and shows many benchmark exemplars meet that test. Read from abstract, introduction and snippets, not in full.

**Limitations (as stated, or my judgement where marked).** Scope is univariate-style benchmarks; the archive's suitability for multi-entity relational problems is not established here (judgement).

**Relevance to TSI.** Direct warning for TSI's evaluation design. Our synthetic scenarios must not be solvable by a one-line marginal statistic, and results on public benchmarks must be read critically.

**What we can learn or implement.** Add a 'trivial baseline' check to the harness (experiment E0). Use the UCR archive for later univariate sanity checks. Report anomaly density and label provenance for every dataset.

*Paraphrased; no text reproduced. Facts are limited to what the source pages showed. Anything not read in full is marked as such.*
