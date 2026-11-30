"""M3: streaming, relation-level, mode-conditioned residual-correlation detector (ADR-0014).

Experimental candidate (``detection/candidates/``, ADR-0009). Conditions the expected residual
correlation matrix ``R_m`` on the observed categorical operating mode ``m`` from the context
channel, while filtering sliding windows to same-mode residuals so mode switches do not mix
distributions or contaminate correlations with transition jumps.

When ``use_context=False`` (RQ1b ablation), ignores context and reduces to a single static
reference fitted on the initial prefix (behaviourally equivalent to M2r).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass

import numpy as np
import numpy.typing as npt

from tsi.modules.detection.baselines._base import Hit, StreamingDetector
from tsi.modules.detection.domain.rolling import (
    Matrix,
    RowBuffer,
    correlation_matrix,
    fit_var1,
    var1_residuals,
)
from tsi.shared.domain.model import Channel, ChannelRole, ObservationBatch


@dataclass(frozen=True)
class ModeRelationConfig:
    train_rows: int = 500
    window: int = 200
    stride: int = 5
    min_rows: int = 50
    mode_warmup: int = 200  # online fallback warmup for unseen modes not in historical references
    ridge: float = 1e-6
    report_threshold: float = 0.1
    use_context: bool = True


@dataclass(frozen=True)
class ModeReference:
    """Scale-invariant per-mode residual correlation matrices keyed by signal channel order."""

    signal_ids: tuple[str, ...]
    correlations: Mapping[int, Matrix]

    def for_signals(self, signal_ids: tuple[str, ...]) -> dict[int, Matrix] | None:
        """Reorder reference matrices to match ``signal_ids``, or ``None`` if incompatible."""
        if set(signal_ids) != set(self.signal_ids):
            return None
        pos = {cid: i for i, cid in enumerate(self.signal_ids)}
        idx = np.array([pos[cid] for cid in signal_ids], dtype=np.intp)
        return {
            mode: np.asarray(mat[np.ix_(idx, idx)], dtype=np.float64)
            for mode, mat in self.correlations.items()
        }


def fit_mode_references(
    batches: Sequence[ObservationBatch],
    channels: Sequence[Channel],
    *,
    ridge: float = 1e-6,
    min_rows: int = 50,
) -> ModeReference:
    """Learn per-mode residual correlation matrices from clean stationary historical runs
    (protocol A6d, ADR-0014: fit seeds 201..205, strictly disjoint from calibration/evaluation)."""
    roles = {c.id: c.role for c in channels}
    signal_ids: tuple[str, ...] | None = None
    accum: dict[int, list[Matrix]] = {}

    for batch in batches:
        sig_idx = [
            i
            for i, cid in enumerate(batch.channel_ids)
            if roles.get(cid, ChannelRole.SIGNAL) is ChannelRole.SIGNAL
        ]
        ctx_idx = [
            i
            for i, cid in enumerate(batch.channel_ids)
            if roles.get(cid, ChannelRole.SIGNAL) is ChannelRole.CONTEXT
        ]
        if not sig_idx or not ctx_idx:
            continue
        cur_sig_ids = tuple(batch.channel_ids[i] for i in sig_idx)
        if signal_ids is None:
            signal_ids = cur_sig_ids
        elif cur_sig_ids != signal_ids:
            raise ValueError("all reference batches must share the same signal channels")
        sig = batch.values[:, sig_idx]
        modes = batch.values[:, ctx_idx[0]]
        coeffs = fit_var1(sig, ridge)
        if coeffs is None:
            continue
        res = var1_residuals(sig, coeffs)
        same_mode = (modes[1:] == modes[:-1]) & ~np.isnan(modes[1:])
        for mode_val in np.unique(modes[1:][same_mode]):
            mask = same_mode & (modes[1:] == mode_val)
            corr = correlation_matrix(res[mask], min_rows)
            if corr is not None:
                accum.setdefault(round(float(mode_val)), []).append(corr)

    if signal_ids is None or not accum:
        raise ValueError("could not estimate any per-mode reference from the supplied batches")
    averaged = {
        mode: np.asarray(np.mean(mats, axis=0), dtype=np.float64) for mode, mats in accum.items()
    }
    return ModeReference(signal_ids=signal_ids, correlations=averaged)


class ModeConditionedRelationDetector(StreamingDetector):
    """M3: streaming VAR(1) residual-correlation detector conditioned on observed operating mode."""

    def __init__(
        self,
        config: ModeRelationConfig | None = None,
        channels: Sequence[Channel] = (),
        *,
        reference: ModeReference | None = None,
    ) -> None:
        self._config = config or ModeRelationConfig()
        detector_id = "m3-mode-relation" if self._config.use_context else "m3-ablation-no-context"
        super().__init__(detector_id, channels)
        self._reference = reference
        self._mode_corrs: dict[int, Matrix] = {}
        self._online_mode_rows: dict[int, list[npt.NDArray[np.float64]]] = {}
        self._train = np.empty((0, 0))
        self._n_train = 0
        self._train_means = np.empty(0)
        self._coefficients: Matrix | None = None
        self._prev_row: npt.NDArray[np.float64] | None = None
        self._prev_mode: int | None = None
        self._res_buf: RowBuffer | None = None
        self._mode_buf: RowBuffer | None = None

    def config(self) -> Mapping[str, object]:
        return {
            "detector": self.detector_id,
            **asdict(self._config),
            "pretrained_modes": sorted(self._reference.correlations) if self._reference else [],
        }

    def _on_start(self, n_channels: int) -> None:
        self._train = np.empty((self._config.train_rows, n_channels))
        self._res_buf = RowBuffer(self._config.window, n_channels)
        self._mode_buf = RowBuffer(self._config.window, 1)
        if self._config.use_context and self._reference is not None:
            reordered = self._reference.for_signals(self._signal_ids)
            if reordered is not None:
                self._mode_corrs.update(reordered)

    def _active_mode(self, context: npt.NDArray[np.float64]) -> int:
        if not self._config.use_context or context.size == 0 or np.isnan(context[0]):
            return 0
        return round(float(context[0]))

    def _fit_initial(self, initial_mode: int) -> None:
        cfg = self._config
        coefficients = fit_var1(self._train, cfg.ridge)
        if coefficients is None:
            raise ValueError("the training prefix has too few complete rows to fit M3")
        self._coefficients = coefficients
        finite = ~np.isnan(self._train)
        counts = finite.sum(axis=0)
        totals = np.where(finite, self._train, 0.0).sum(axis=0)
        self._train_means = np.asarray(
            np.where(counts > 0, totals / np.maximum(counts, 1), 0.0), dtype=np.float64
        )
        res = var1_residuals(self._train, coefficients)
        ref = correlation_matrix(res, cfg.min_rows)
        if ref is None:
            raise ValueError("the training prefix gives no usable residual correlation")
        # Keep historical reference for known modes; always seed initial mode if absent or ablation.
        if not cfg.use_context or initial_mode not in self._mode_corrs:
            self._mode_corrs[initial_mode] = ref
        # Seed residual buffer with trailing residuals from the clean training prefix.
        assert self._res_buf is not None
        assert self._mode_buf is not None
        tail = res[-cfg.window :]
        for r in tail:
            self._res_buf.push(r)
            self._mode_buf.push(np.array([float(initial_mode)]))

    def _process_row(
        self, step: int, row: npt.NDArray[np.float64], context: npt.NDArray[np.float64]
    ) -> Iterable[Hit]:
        cfg = self._config
        mode = self._active_mode(context)
        if self._n_train < cfg.train_rows:
            self._train[self._n_train] = row
            self._n_train += 1
            self._prev_row = row
            self._prev_mode = mode
            if self._n_train == cfg.train_rows:
                self._fit_initial(mode)
            return []

        assert self._coefficients is not None
        assert self._prev_row is not None
        assert self._res_buf is not None
        assert self._mode_buf is not None

        # Skip the 1-step boundary across a mode switch so mean jumps do not pollute residuals.
        same_mode = (not cfg.use_context) or (self._prev_mode == mode)
        if same_mode:
            if np.isnan(self._prev_row).any() or np.isnan(row).any():
                prev_imp = np.where(np.isnan(self._prev_row), self._train_means, self._prev_row)
                residual = row - prev_imp @ self._coefficients.T
                residual[np.isnan(row) | np.isnan(self._prev_row)] = np.nan
            else:
                residual = row - self._prev_row @ self._coefficients.T
            self._res_buf.push(residual)
            self._mode_buf.push(np.array([float(mode)]))
            if mode not in self._mode_corrs:
                bucket = self._online_mode_rows.setdefault(mode, [])
                if not np.isnan(residual).all():
                    bucket.append(residual)
                if len(bucket) >= cfg.mode_warmup:
                    ref = correlation_matrix(np.vstack(bucket), cfg.min_rows)
                    if ref is not None:
                        self._mode_corrs[mode] = ref
                        del self._online_mode_rows[mode]

        self._prev_row = row
        self._prev_mode = mode

        if (step + 1) % cfg.stride != 0 or mode not in self._mode_corrs:
            return []

        recent_res = self._res_buf.last(self._res_buf.size)
        recent_modes = self._mode_buf.last(self._mode_buf.size)[:, 0]
        selected = recent_res[recent_modes == float(mode)] if cfg.use_context else recent_res
        curr_corr = correlation_matrix(selected, cfg.min_rows)
        if curr_corr is None:
            return []
        # Scale by sqrt(n_eff / window) so shorter post-switch windows (n_eff < window) have the
        # same null sampling variance as full-length calibration windows (prevents post-switch
        # finite-sample false-alarm bursts).
        n_eff = int(selected.shape[0])
        scale = float(np.sqrt(min(n_eff, cfg.window) / cfg.window))
        score = scale * np.abs(curr_corr - self._mode_corrs[mode])
        hits: list[Hit] = []
        for i, j in zip(*np.triu_indices(score.shape[0], k=1), strict=True):
            if score[i, j] >= cfg.report_threshold:
                hits.append(("relation", (int(i), int(j)), float(score[i, j])))
        return hits
