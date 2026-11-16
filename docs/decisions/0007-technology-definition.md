# ADR-0007: Technology definition and claims policy

Status: accepted (2026-11-14, owner chose option A in `docs/research/stage_2b_report.md`, section 6).

## Context
The original definition ("an AI technology for learning, understanding, modelling and predicting
the behaviour of dynamic, interconnected systems") is a field, not a mechanism. The literature
research (`docs/research/`) found verified prior art for each capability it names: cross-domain
pre-trained forecasters, graph-based multivariate anomaly detection, causal discovery for time
series, detection of changes in dependence structure, regime-switching models and conformal
calibration under shift. The two candidate contributions were not defensible as novelty: a
relation-level benchmark is largely pre-empted at generator level (C1), and context-conditioned
relation baselines with calibrated scores are a combination of existing ideas (H1). One gap
(cross-domain transfer of relation-change detectors, G5) had no direct occupant in a single search
pass. The literature coverage is partial (8 of 24 areas partly covered).

## Decision
1. **Name.** The project keeps the name TSI for continuity. The expansion "Temporal Systems
   Intelligence" is a label, not a claim. The name can be revisited at any time at no cost.
2. **Definition.** TSI is an **experimental, open research framework** for relation-aware change
   detection in monitored systems: it provides a domain-independent observation model, a
   leak-free simulation and evaluation harness, a set of baseline and candidate detectors, and
   online calibration, so that hypotheses about relationship change can be tested reproducibly
   across entity types.
3. **Claims policy.**
   - No document, README or package description may call TSI novel, first, universal or a new
     paradigm until a pre-registered experiment supports the specific claim.
   - Universality is a hypothesis (H-U), tested by experiment E5 (the same core, configured only,
     on three simulated domain profiles).
   - Synthetic results are never presented as evidence of real-world performance.
   - Negative results are recorded in `docs/research/` with the same care as positive ones.
4. **Research questions (all falsifiable; criteria in `docs/research/novelty_assessment.md`, G).**
   - RQ1 (H1): does conditioning relation baselines on observed context reduce false alarms at
     regime changes versus a static relation baseline, at equal detection delay and recall?
   - RQ2 (G5): does a relation-change detector configured on one simulated domain keep its
     performance on others without retraining?
   - RQ3 (sanity): do simple baselines (rolling correlation, VAR-coefficient deviation) already
     match RQ1's method? If yes, the honest conclusion is that the extra machinery is not needed.
5. **Smallest coherent core** (see `docs/architecture/core_mechanisms.md`): observation model,
   simulator with ground truth, baselines, one relation-deviation detector with and without
   context conditioning, online calibration, evaluation harness.
6. **Explicitly out of scope for now:** training foundation models, a novel causal-discovery
   algorithm, continual learning, reinforcement learning, digital twins, an API, a UI, persistence
   of observations, durable messaging.
7. **Stop rule.** After experiment E2 (see roadmap, Gate 4): if simple baselines match the
   candidate method, stop describing a mechanism and record the negative result. After E5: if
   universality fails, restrict the claim to the domains where it held.

## Consequences
- README and package description must be corrected to match this definition (package description
  done in ADR-0006's commit; README intro done with this ADR).
- The roadmap's Stage 4 prototype is the next engineering work. Product-style modules (device
  management, ingestion APIs, REST, Postgres telemetry) are postponed (audit 6.5).
- Value may end up being the harness, the discipline and the negative results rather than an
  algorithm. This is accepted.
- Open-source licence choice stays pending until the core exists; patent search for the closest
  prior art (US 8,645,304 B2 seen) needs legal review, not mine.

## Amendment 2026-11-15
The multimode process monitoring literature (`docs/research/prior_art_deep_read.md`, L-29) shows that the idea
behind H1 is established. RQ1 is therefore a **confirmation** of a known principle in our simulator,
not a test of a new mechanism. The claims policy stands unchanged: no novelty claim. Candidate work
(M3) is framed as the streaming, relation-level, mode-aware baseline needed for a fair comparison, and the
project's value is the harness and the comparison, with RQ2 (transfer across entity types) as the
one question without a direct occupant found in a limited search.
