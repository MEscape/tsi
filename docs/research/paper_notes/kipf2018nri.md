# Neural Relational Inference for Interacting Systems

| Field | Value |
|---|---|
| Authors | Thomas Kipf, Ethan Fetaya, Kuan-Chieh Wang, Max Welling, Richard Zemel |
| Year | 2018 |
| Venue / repository | ICML 2018 (35th); arXiv:1802.04687 |
| Verified link | https://arxiv.org/abs/1802.04687 |
| Verification | V1 (metadata seen in this session) |

**Main contribution.** Unsupervised model that infers an explicit interaction graph while learning dynamics from observed trajectories.

**Technical approach.** Variational autoencoder whose latent code is the interaction graph; reconstruction via graph neural networks. Recovers ground-truth interactions in simulated physical systems; also applied to motion-capture and sports-tracking data.

**Limitations (as stated, or my judgement where marked).** How it handles time-varying graphs was not verified here; check before using it as a baseline for structural change.

**Relevance to TSI.** Shows that entity relations can be inferred jointly with dynamics, supporting a relation-centred core, and that simulated systems with known interactions are an accepted evaluation style.

**What we can learn or implement.** Borrow the evaluation style (simulate interacting entities with a known graph, measure graph recovery). Consider as an optional baseline.

*Paraphrased; no text reproduced. Facts are limited to what the source pages showed. Anything not read in full is marked as such.*
