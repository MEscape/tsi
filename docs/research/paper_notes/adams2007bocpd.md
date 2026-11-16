# Bayesian Online Changepoint Detection

| Field | Value |
|---|---|
| Authors | Ryan Prescott Adams, David J. C. MacKay |
| Year | 2007 |
| Venue / repository | arXiv:0710.3742 (peer-reviewed venue not verified) |
| Verified link | https://arxiv.org/abs/0710.3742 |
| Verification | V1 (metadata seen in this session) |

**Main contribution.** An online Bayesian algorithm that maintains a probability distribution over the time since the last changepoint (the run length) and also yields a predictive distribution for the next observation.

**Technical approach.** Recursive message passing over run lengths; modular with conjugate-exponential observation models; assumes parameters before and after a changepoint are independent. Demonstrated on three real datasets.

**Limitations (as stated, or my judgement where marked).** The independence assumption between segments and the focus on generative-parameter changes (judgement: relations between variables are not modelled explicitly).

**Relevance to TSI.** A mature, cheap change-point baseline and a source of the run-length concept for streaming detection delay.

**What we can learn or implement.** Use as a baseline detector on residuals or on rolling relation statistics.

*Paraphrased; no text reproduced. Facts limited to what the source pages showed.*
