# TSI research direction

Long-term question: can TSI contribute a genuinely new mechanism or architecture for temporal
systems intelligence, rather than a combination of existing techniques?

Candidate directions (after the engineering foundation is stable): adaptive anomaly detection,
temporal representation learning, cross-device behavioural modelling, causal dependency discovery,
multivariate forecasting, continual learning, online model adaptation, uncertainty estimation.

## Rules for claiming novelty

1. Combining existing technologies is not novelty.
2. Every proposed idea is stated as a falsifiable hypothesis before it is implemented.
3. It is compared against established baselines (for example seasonal-naive and ARIMA-style
   forecasters, z-score/EWMA/isolation-forest detectors) on identical, reproducible scenarios.
4. Results are reproducible from a seed, a scenario hash and a model version.
5. Failures and negative results are recorded here, not discarded.

Experiments live in `experiments/`; notes and results live in this directory.
