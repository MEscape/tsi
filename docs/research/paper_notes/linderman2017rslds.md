# Recurrent Switching Linear Dynamical Systems

| Field | Value |
|---|---|
| Authors | Scott W. Linderman, Andrew C. Miller, Ryan P. Adams, David M. Blei, Liam Paninski, Matthew J. Johnson |
| Year | 2017 |
| Venue / repository | AISTATS 2017; arXiv:1610.08466 |
| Verified link | https://arxiv.org/abs/1610.08466 |
| Verification | V1 (metadata seen in this session) |

**Main contribution.** Extends switching linear dynamical systems so the switching between dynamical modes can depend on observations, continuous latent states or exogenous inputs, with fast Bayesian inference.

**Technical approach.** Discrete latent mode with Markov dynamics, conditionally linear-Gaussian continuous state, stick-breaking logistic regression for the recurrent dependence, Polya-gamma augmentation for inference. Tested on synthetic data and basketball-player recordings.

**Limitations (as stated, or my judgement where marked).** Linear modes; scalability and non-stationary mode libraries are not assessed here (judgement).

**Relevance to TSI.** Direct prior art for regime models whose switching depends on context, which weakens any novelty claim for 'context-conditioned regimes'.

**What we can learn or implement.** Candidate regime-aware baseline for the simulator; also a way to generate data with context-dependent regime changes.

*Paraphrased; no text reproduced. Facts limited to what the source pages showed.*
