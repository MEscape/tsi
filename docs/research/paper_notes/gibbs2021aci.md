# Adaptive Conformal Inference Under Distribution Shift

| Field | Value |
|---|---|
| Authors | Isaac Gibbs, Emmanuel Candès |
| Year | 2021 |
| Venue / repository | arXiv:2106.00170 (peer-reviewed venue not verified) |
| Verified link | https://arxiv.org/abs/2106.00170 |
| Verification | V1 (metadata seen in this session) |

**Main contribution.** Online method for forming prediction sets when the data-generating distribution shifts in unknown ways; achieves the target long-run coverage without assumptions on the data process.

**Technical approach.** Wraps any black-box predictor; tracks a single parameter via a simple online update of the miscoverage level using recent error history. Tested on two real datasets.

**Limitations (as stated, or my judgement where marked).** Guarantee concerns prediction sets for a target quantity; applicability to relation-level claims is not shown (judgement).

**Relevance to TSI.** Cheap, well-founded ingredient for calibrated thresholds under drift (gap G3).

**What we can learn or implement.** Implement as the calibration layer and test whether the long-run coverage property survives relation-level scores (experiment E4).

*Paraphrased; no text reproduced. Facts are limited to what the source pages showed. Anything not read in full is marked as such.*
