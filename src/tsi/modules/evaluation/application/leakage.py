"""Leakage checks of experiment E0 and ADR-0013.

See docs/experiments/evaluation_protocol.md and ADR-0013.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import numpy.typing as npt

from tsi.modules.detection.contracts import Alarm
from tsi.modules.evaluation.application.runner import DetectorFactory, feed
from tsi.modules.simulation.contracts import ObservationRun
from tsi.modules.simulation.contracts.ground_truth import GroundTruth
from tsi.shared.domain.model import ChannelRole, ObservationBatch, ObservationStatus


def _signature(alarms: list[Alarm]) -> dict[tuple[int, str, frozenset[str]], float]:
    return {(a.step, a.kind, frozenset(a.channels)): a.score for a in alarms}


def identifier_invariance(
    factory: DetectorFactory, run: ObservationRun, seed: int, chunk_rows: int = 100
) -> list[str]:
    """Rename and reorder the channels at random; the detector's alarms must be the same up to the
    renaming. A detector that reads meaning out of identifiers or column positions fails.

    Returns human-readable differences (empty means the check passed).
    """
    batch = run.observations
    rng = np.random.default_rng(seed)
    order = rng.permutation(batch.n_channels)
    new_ids = tuple(f"z{k}" for k in rng.permutation(batch.n_channels))
    renamed = ObservationBatch(new_ids, batch.times, batch.values[:, order], batch.status[:, order])
    back = {new_ids[j]: batch.channel_ids[order[j]] for j in range(batch.n_channels)}

    original = _signature(feed(factory(run.channels), run, chunk_rows))
    declared = {channel.id: channel for channel in run.channels}
    shuffled_channels = tuple(
        replace(declared[batch.channel_ids[order[j]]], id=new_ids[j])
        for j in range(batch.n_channels)
    )
    shuffled_run = ObservationRun(
        scenario_hash=run.scenario_hash,
        entities=run.entities,
        channels=shuffled_channels,
        declared_relations=run.declared_relations,
        observations=renamed,
    )
    mapped = {
        (step, kind, frozenset(back[c] for c in channels)): score
        for (step, kind, channels), score in _signature(
            feed(factory(shuffled_channels), shuffled_run, chunk_rows)
        ).items()
    }

    problems: list[str] = []
    for missing in sorted(original.keys() - mapped.keys(), key=lambda k: k[0])[:5]:
        problems.append(f"alarm lost after shuffling: {missing}")
    for extra in sorted(mapped.keys() - original.keys(), key=lambda k: k[0])[:5]:
        problems.append(f"alarm appeared after shuffling: {extra}")
    for common in original.keys() & mapped.keys():
        if not np.isclose(original[common], mapped[common], rtol=1e-6, atol=1e-9):
            problems.append(f"score changed after shuffling: {common}")
            break
    return problems


def metadata_is_label_free(run: ObservationRun) -> bool:
    """True if everything other than the values is constant, hence cannot predict a label.

    For scenarios with missingness or outages (S5, S6), use :func:`metadata_predictiveness_auroc`
    (protocol E0: AUROC below 0.55).
    """
    batch = run.observations
    regular = np.unique(np.diff(batch.times)).size <= 1
    complete = bool(np.all(batch.status == ObservationStatus.OK))
    return regular and complete


def roc_auc(scores: npt.NDArray[np.float64], labels: npt.NDArray[np.bool_]) -> float:
    """Exact tie-aware AUROC via average ranks (Mann-Whitney U). Returns 0.5 for constant labels."""
    n_pos = int(labels.sum())
    n_neg = int(labels.size - n_pos)
    if n_pos == 0 or n_neg == 0:
        return 0.5
    order = np.argsort(scores, kind="mergesort")
    sorted_scores = scores[order]
    ranks = np.empty(scores.size, dtype=np.float64)
    i = 0
    while i < scores.size:
        j = i + 1
        while j < scores.size and sorted_scores[j] == sorted_scores[i]:
            j += 1
        avg_rank = 0.5 * (i + 1 + j)
        ranks[order[i:j]] = avg_rank
        i = j
    rank_sum_pos = float(ranks[labels].sum())
    return (rank_sum_pos - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def _fault_step_mask(n_steps: int, truth: GroundTruth) -> npt.NDArray[np.bool_]:
    mask = np.zeros(n_steps, dtype=bool)
    for fault in truth.relation_faults:
        mask[fault.start_step : fault.end_step] = True
    for anomaly in truth.value_anomalies:
        mask[anomaly.start_step : anomaly.end_step] = True
    return mask


def _linear_cv_auroc(
    features: npt.NDArray[np.float64], labels: npt.NDArray[np.bool_], n_folds: int = 5
) -> float:
    """Out-of-fold ridge linear classifier AUROC (pure NumPy, deterministic, no external deps)."""
    if features.ndim == 1:
        features = features[:, None]
    n = features.shape[0]
    if labels.sum() == 0 or labels.sum() == n or features.shape[1] == 0:
        return 0.5
    # Standardise non-constant columns; drop constant ones.
    std = features.std(axis=0)
    keep = std > 1e-12
    if not np.any(keep):
        return 0.5
    x = (features[:, keep] - features[:, keep].mean(axis=0)) / std[keep]
    y = labels.astype(np.float64)
    # Contiguous block folds prevent temporal/burst autocorrelation leakage between train and test.
    folds = np.minimum((np.arange(n) * n_folds) // n, n_folds - 1)
    oof = np.zeros(n, dtype=np.float64)
    reg = np.eye(x.shape[1] + 1)
    reg[-1, -1] = 0.0
    for fold in range(n_folds):
        tr = folds != fold
        te = ~tr
        if not np.any(te) or not np.any(tr):
            continue
        x_tr = np.column_stack([x[tr], np.ones(int(tr.sum()))])
        x_te = np.column_stack([x[te], np.ones(int(te.sum()))])
        weights = np.linalg.solve(x_tr.T @ x_tr + 10.0 * reg, x_tr.T @ y[tr])
        oof[te] = x_te @ weights
    return roc_auc(oof, labels)


def metadata_predictiveness_auroc(run: ObservationRun, truth: GroundTruth) -> float:
    """Classifier AUROC predicting fault steps from metadata alone (timestamps and MISSING status).

    Protocol E0 requires AUROC < 0.55 (not meaningfully above chance). Returns 0.5 when metadata
    is constant or there are no fault steps.
    """
    batch = run.observations
    labels = _fault_step_mask(batch.n_rows, truth)
    if labels.sum() == 0 or labels.sum() == batch.n_rows:
        return 0.5
    missing = (batch.status == ObservationStatus.MISSING).astype(np.float64)
    missing_count = missing.sum(axis=1, keepdims=True)
    dt = np.diff(batch.times).astype(np.float64)
    dt_col = np.r_[np.median(dt) if dt.size else 0.0, dt][:, None]
    features = np.hstack([missing, missing_count, dt_col])
    return _linear_cv_auroc(features, labels)


def context_predictiveness_auroc(
    runs: list[tuple[ObservationRun, GroundTruth]],
) -> float:
    """Symmetric AUROC (>= 0.5) of context channel(s) predicting fault steps pooled over runs.

    Checks ADR-0013's requirement that observed operating context is not a proxy for fault labels.
    """
    ctx_blocks: list[npt.NDArray[np.float64]] = []
    label_blocks: list[npt.NDArray[np.bool_]] = []
    for run, truth in runs:
        ctx_indices = [i for i, c in enumerate(run.channels) if c.role is ChannelRole.CONTEXT]
        if not ctx_indices:
            continue
        ctx_vals = np.nan_to_num(run.observations.values[:, ctx_indices], nan=-1.0)
        ctx_blocks.append(ctx_vals)
        label_blocks.append(_fault_step_mask(run.observations.n_rows, truth))
    if not ctx_blocks:
        return 0.5
    x = np.vstack(ctx_blocks)
    y = np.concatenate(label_blocks)
    if y.sum() == 0 or y.sum() == y.size:
        return 0.5
    best = 0.5
    for col in range(x.shape[1]):
        auc = roc_auc(x[:, col], y)
        best = max(best, auc, 1.0 - auc)
    cv_auc = _linear_cv_auroc(x, y)
    return max(best, cv_auc, 1.0 - cv_auc)
