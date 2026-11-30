# ADR-0013: Context channels, regime scenarios S2/S3, and channel roles in detectors

Status: **accepted** (2026-11-15; owner chose "continue recommended"). Implemented in steps S-01, S-02,
S-21, D-01, V-03; see the implementation notes at the end.

## Context
RQ1 asks whether conditioning relation baselines on observed context reduces false alarms at
legitimate regime changes. The simulator has no context and no regime changes, and detectors cannot tell
a context channel from a signal (they treat every column as a signal). `ObservationRun.channels`
already carries `role`, but detectors never see it. The prior-art read (`docs/research/prior_art_deep_read.md`)
adds a comparator, a linear model with exogenous input (VARX).

## Decision (proposal)
1. **Context in the simulator.** A `ContextSpec` holds a number of modes, a schedule of
   `(step, mode)` switches and, per mode, the correlation structure of the signal channels (full
   override of the base relations) and an optional per-mode mean shift in standard deviations. One
   context channel (`ctx.mode`, categorical codes, role `context`, owned by an entity of kind
   `generic`) is emitted in the observations. The mode index is something a real source could report;
   it is not a label.
2. **Ground truth.** New `RegimeChange(step, from_mode, to_mode)` records in `GroundTruth`, explicitly
   *legitimate*, never merged with `RelationFault`. Relation faults act on top of the mode's structure.
3. **Scenarios.** S2: regime schedule only, no fault. S3a: faults inside stable regimes. S3b: a fault that
   starts within one tolerance window after a regime change (the adversarial case).
4. **Roles in detectors.** `DetectorFactory` becomes `Callable[[Sequence[Channel]], Detector]`: a
   deployed detector knows its channel declarations. `StreamingDetector` splits each row into signal
   and context columns; alarms are over signal channels only; M0, M1, M2, M2r ignore the context
   columns; M3 and VARX use them. The runner passes `run.channels`.
5. **Metrics.** Add false alarms per regime change (FAR-RC, protocol section 4) to the operating
   point, computed in `evaluation.domain` from `RegimeChange` events.
6. **Protocol.** Amendment A3 (below in the protocol) fixes the VARX comparator and the extended
   "strongest static baseline" rule before any S2 run.

## Alternatives considered
- Context as an ordinary numeric channel without a role: rejected, detectors would raise alarms
  on it and could not use it.
- Passing roles through each batch: rejected, roles are declarations, not data.

## Consequences
All baselines, their tests and the runner change signature once. Tests required: role-awareness (no
alarm names a context channel), identifier invariance still holds, ground truth separation unchanged,
regime changes are not counted as relation faults, simulator marginals per mode are documented and tested.
Leakage check: the context channel must not be predictive of fault labels in S3a (a classifier test).

## Open questions
- Number of modes and whether a continuous context (load) is needed for E5 across domains.
- Whether mode-dependent mean shifts make the scenario trivial for single-channel detectors (to be
  checked like E0b for S1).

## Implementation notes (2026-11-15)
- The context channel jumps at the switch step; the process follows by a linear blend of the old and
  the new mode over `transition_steps` (0: at once). Blends of correlation matrices stay valid
  correlation matrices.
- Faults are defined **relative to the mode in force** (`fault_delta`, default -0.5), see protocol
  amendment A5; absolute faults let a static detector separate fault from regime by size.
- Scenarios without context keep their scenario hash and their data bit for bit (golden hashes).
- `DetectorFactory` takes the channel declarations; context channels are never alarm subjects.
- FAR-RC counts false episodes in `[t, t + tolerance]` after each regime change, averaged. It is only
  informative at a deployable operating point (amendment A5b), because an oracle threshold removes
  the false alarms by construction.
- Completed follow-up (2026-11-30): C0/C1 calibration runs with `ctx.mode` and calibrated operating
  point (A5b, A6a, A6c), VARX comparator (D-03), M3 mode-conditioned candidate (ADR-0014, D-02),
  crash-free mode-balanced S3a/S3b (A6e), and context-to-fault AUROC leakage checks.
