# Evaluating Real-Time Anomaly Detection Algorithms: The Numenta Anomaly Benchmark

| Field | Value |
|---|---|
| Authors | Alexander Lavin, Subutai Ahmad |
| Year | 2015 |
| Venue / repository | IEEE ICMLA 2015, pp. 38-44 (DOI 10.1109/ICMLA.2015.141) |
| Verified link | https://doi.org/10.1109/ICMLA.2015.141 |
| Verification | V1 (metadata seen in this session) |

**Main contribution.** A benchmark and scoring scheme for streaming anomaly detection that rewards early detection and penalises false alarms; corpus of 58 labelled files (per the repository README seen on a fork).

**Technical approach.** Open-source evaluation framework with bundled detectors, including a Bayesian changepoint method and the authors' HTM approach.

**Limitations (as stated, or my judgement where marked).** Dataset label quality is criticised by wu2021flawed (which names Numenta data). Data licence not verified.

**Relevance to TSI.** Source of streaming-aware scoring ideas (delay-sensitive) that fit TSI's online setting.

**What we can learn or implement.** Adopt delay-aware scoring for our metrics. Check repository licence before using the data.

*Paraphrased; no text reproduced. Facts are limited to what the source pages showed. Anything not read in full is marked as such.*
