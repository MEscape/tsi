# Prior art, deeper read (Stage 2c)

Status: 2026-11-15. Goal: find out, before building the candidate method M3, whether the closest prior
art already does what hypothesis H1 proposes. Result: it does not do exactly that, but it covers most of
the ground, and H1's room for novelty is smaller than assumed.

## Reading depth (stated honestly)

| Paper | What I read | Level |
|---|---|---|
| CHASM (Khamesi, Cohen, Adams, Bodenham; arXiv 2605.07852, May 2026) | Abstract, introduction, method (algorithm and theory statements), experiment section, limitations, reference list. Proofs not checked. | Large part of the full text |
| Causal-RuLSIF (Gao, Addanki, Yu, Rossi, Kocaoglu; arXiv 2407.07290, AISTATS 2025) | Abstract, contributions, algorithm overview, problem formulation, via search extracts; third-party summaries for assumptions | Extracts only |
| CANDI (Kim, Mok, Lee, Shin, Yoon; arXiv 2604.01845, Apr 2026) | Abstract, introduction and conclusion extracts | Extracts only |
| CGSTA (arXiv 2602.20468) | Only the earlier abstract-level snippet ("stability-aware alignment" to curb false alarms from noisy dynamic graphs) | Abstract only, **not re-read** |
| ODMDwC (Wadinger, Kvasnica, Kawahara; arXiv 2407.05976) | Abstract and highlights | Abstract only |

Anything below that depends on the "extracts only" or "abstract only" rows is provisional.

## What each does, and how it relates to TSI

**CHASM** monitors the leading eigenvalues of a recursively estimated first-order transition operator
(online DMD with a forgetting factor), aligns them across time with an assignment step, and applies a
complex-valued MEWMA chart. It targets a *global* change of the VAR(1) transition matrix, one change
per stream (restart after detection), and is evaluated with ARL0/ARL1 and F1 on synthetic VAR data
(dimension 2 to 40) and on embeddings of images, text and video. Six competitors are compared.
Their stated limitations: repeated eigendecompositions, a forgetting factor that needs tuning, and
extension to covariance or adjacency matrices as future work.
- *Overlap:* it is a modern, strong detector of dependence change; it is the natural comparator for any
  relation-change method.
- *Difference:* no localisation to pairs, no context, no calibration of per-relation alarms, global
  statistic only.
- **Consequence for our simulator [Judgement, not run]:** CHASM tracks the lagged transition matrix.
  Scenario S1 changes only the contemporaneous innovation correlation while the transition matrix stays
  `phi * I`. CHASM should therefore be as blind to S1 as our lag-coefficient baseline M2. This is
  the same point ADR-0012 now makes, and it means S1 alone cannot be used to compare against
  CHASM-style methods; scenario S1b (lagged coupling) is needed for a fair comparison.

**Causal-RuLSIF** runs PCMCI to get a superset of causal parents for each component, builds time
series segments per parent configuration, and applies a relative-density-ratio estimator on sliding
windows to find change points in the conditional distribution `p(X_j | parents)`. It localises changes
to *components* (and outputs parent sets before and after), has theory (confidence intervals for the
change point under assumptions), and is validated on synthetic data; it is designed for
discrete-valued series and, per a third-party summary, assumes one change point per component.
- *Overlap:* mechanism-level localisation conditioned on other variables exists.
- *Difference:* discrete values, no continuous seasonal systems, no operating-context separation,
  offline-style windows.

**CANDI** adapts a pre-trained multivariate detector at test time using unlabeled samples chosen as
likely false positives and a lightweight structure-aware module; it reports up to 14 percent AUROC
gain over a test-time-adaptation baseline with under 2 percent of the test data.
- *Overlap:* the false-alarm-under-shift problem is treated as important and solved by adaptation.
- *Difference:* implicit adaptation without declared context; relations not scored or localised.

**ODMDwC** (abstract level) applies online dynamic mode decomposition *with control* to change-point
detection in industrial streams; control inputs play the role of exogenous conditions.
- **Overlap with H1 is closer than anything I had found before:** modelling the effect of an
  exogenous input on the dynamics, and detecting changes in what remains, is the same idea as
  conditioning on context. [Judgement from the abstract only; the paper should be read before any
  claim about how much of H1 it covers.]
- *Likely difference:* DMD-with-control models the mean dynamics driven by an input; H1 conditions the
  *correlation structure* of the innovations on context. Whether this difference matters is exactly
  what the S2 experiment can show, and it is cheap to include a linear-with-exogenous-input baseline
  (VARX) as a stand-in for the DMD-with-control idea.

## Effect on the novelty assessment

- H1 (context-conditioned relation baselines with calibrated scores) is still not found as one method,
  but every ingredient now has a closer relative: context-driven switching (rSLDS), exogenous-input
  dynamics detection (ODMDwC), mechanism-level localisation (Causal-RuLSIF), shift-robust adaptation
  (CANDI), operator-level global change detection (CHASM), conformal false-alarm control (2026
  preprints). **Probability that H1 is publishable as a novel mechanism: low.** It remains a cheap,
  useful empirical question.
- The prior-art gate stays as decided in `stage_2b_report.md`: no defensible novel technical
  contribution is claimed.
- A possible reframing that is more honest and still useful: a *controlled comparison study* of when
  context conditioning of relation baselines matters (S2/S3), including a VARX comparator and a
  spectral comparator (CHASM-like), reported with negative results as readily as positive ones.

## Concrete consequences for the plan
1. Add **VARX static baseline** (exogenous context as input) to the S2/S3 comparison set (protocol
   amendment A3 before the first S2 run).
2. Add a **CHASM-like spectral monitor** as an optional comparator; expect blindness on S1, evaluate
   on S1b. Check the authors' code availability and licence (a repository is named in the paper for
   competitors, not for CHASM itself, so none is assumed).
3. Read ODMDwC fully before writing M3 (task in `BACKLOG.md`).
4. Report ARL0/ARL1 next to the event-level metrics so results can be compared with this literature.
5. Keep CHASM's single-change evaluation in mind: our protocol has multiple events per run; the
   "restart after detection" convention may be needed for spectral comparators.

## L-29 result (2026-11-15): multimode process monitoring already covers the idea behind H1

Search extracts only (six sources, listed in `papers.bib` under L-29; none read beyond abstracts and
snippets; authors not verified). What they show:

- Industrial processes switch between operating modes with different means, variances **and
  correlations**; a monitor built for one mode raises false alarms in another. [stated in the sources]
- The standard remedy is established and old (a 2011 paper is among the sources; reviews appeared in
  2019 and about 2022): identify the mode (clustering, Gaussian mixtures, density-based detection),
  build one model per mode (PCA, CCA, regression), model the **transition** between stable modes
  separately, and use adaptive thresholds. One source reports a normal transition being flagged as a
  fault when transitions were not modelled.
- Methods exist for both cases: mode known (the premise of at least one approach) and mode unknown
  (automatic identification).
- At least one line of work monitors the **correlation of process variables** directly, arguing that it
  must follow the process mechanism in every stable or transition mode, which is hypothesis H1 in
  other words.

**Consequences [Judgement; extracts only]**
1. H1 is, in substance, an established principle of multimode process monitoring. It is not a
   candidate for a novelty claim. Probability that a mechanism claim around H1 would be defensible:
   **very low**.
2. M3 reduces to a streaming, relation-level version of a per-mode (known-mode) static reference. The
   simplest implementation is already close to M2r computed separately per observed mode. Expect it to
   work when the mode is observed and the structure per mode is stable.
3. What remains of value is *different in kind*: an open, reproducible harness with ground truth for
   relation changes and regime changes; a controlled comparison of mode-aware and mode-blind detectors;
   explicit separation of observation faults, regime changes and relation faults; calibration; and a test
   across entity types (G5, still without a direct occupant found). These are engineering and
   evaluation contributions.
4. RQ1 remains worth running as a **confirmation** of an established principle in our simulator. A
   negative result would be surprising and would first point at the simulator.
5. Transitions between modes are a known difficulty in this literature; scenario S2 should include
   gradual transitions, not only abrupt switches (backlog S-21).
