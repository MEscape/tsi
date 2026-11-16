# Experiments

Reproducible research experiments (seed, scenario hash, model version recorded for each).
See `docs/research/README.md` for the rules every experiment follows.

## Boundary
Code here is composition code. It may import module `contracts`, `evaluation.application`,
`detection.baselines`, `detection.candidates`, `profiles` and the shared kernel, but never other
module internals and never the simulation ground-truth contract. The architecture test
`test_experiments_respect_their_boundary` enforces this (ADR-0009).
