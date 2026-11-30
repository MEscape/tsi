"""VARX static comparator: VAR(1) with exogenous context input and static residual correlation.

Implements protocol amendment A3a / backlog D-03 (stand-in for the exogenous-input dynamics idea
of ODMDwC). Fits ``x[t] = A x[t-1] + B u[t] + c + e[t]`` where ``u[t]`` is the observed context,
and scores deviations of the rolling residual correlation from a single static reference.

When clean multi-mode reference batches are supplied (disjoint fit seeds, ADR-0014), the
exogenous mean-shift coefficient ``B`` (in standardized units) is estimated across modes so VARX
cancels legitimate exogenous mean shifts while remaining static in its correlation reference.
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
)
from tsi.shared.domain.model import Channel, ChannelRole, ObservationBatch


@dataclass(frozen=True)
class VarxConfig:
    train_rows: int = 500
    window: int = 200
    stride: int = 5
    min_rows: int = 50
    ridge: float = 1e-4
    report_threshold: float = 0.1


def estimate_exogenous_shift(
    batches: Sequence[ObservationBatch], channels: Sequence[Channel]
) -> dict[str, npt.NDArray[np.float64]]:
    """Estimate per-signal standardized shift per unit of each context channel across clean runs.

    Returns ``{signal_id: beta_context}`` where ``beta_context`` has one slope per context column
    (in units of each signal's baseline std) so it transfers across runs with different scales.
    """
    roles = {c.id: c.role for c in channels}
    per_sig: dict[str, list[tuple[npt.NDArray[np.float64], npt.NDArray[np.float64]]]] = {}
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
        ctx = batch.values[:, ctx_idx]
        for idx in sig_idx:
            cid = batch.channel_ids[idx]
            col = batch.values[:, idx]
            ok = ~np.isnan(col) & ~np.isnan(ctx).any(axis=1)
            if ok.sum() < 10:
                continue
            per_sig.setdefault(cid, []).append((col[ok], ctx[ok]))

    betas: dict[str, npt.NDArray[np.float64]] = {}
    for cid, segments in per_sig.items():
        # Estimate pooled within-segment std so mode shifts do not inflate std.
        within_vars = [float(np.var(y)) for y, _ in segments if y.size > 1]
        scale = float(np.sqrt(np.mean(within_vars))) if within_vars else 1.0
        if scale < 1e-12:
            scale = 1.0
        ys = np.concatenate([y / scale for y, _ in segments])
        us = np.vstack([u for _, u in segments])
        x = np.column_stack([us, np.ones(us.shape[0])])
        reg = np.diag([1e-4] * us.shape[1] + [0.0])
        weights = np.linalg.solve(x.T @ x + reg, x.T @ ys)
        betas[cid] = np.asarray(weights[:-1], dtype=np.float64)
    return betas


def _fit_varx1(
    signals: Matrix, contexts: Matrix, ridge: float
) -> tuple[Matrix, Matrix, Matrix] | None:
    """Fit ``x[t] = A x[t-1] + B u[t] + c + e[t]`` over consecutive NaN-free pairs."""
    prev_x, curr_x = signals[:-1], signals[1:]
    curr_u = contexts[1:]
    ok = ~(
        np.isnan(prev_x).any(axis=1)
        | np.isnan(curr_x).any(axis=1)
        | (np.isnan(curr_u).any(axis=1) if curr_u.shape[1] else False)
    )
    n_sig, n_ctx = signals.shape[1], contexts.shape[1]
    if int(ok.sum()) < n_sig + n_ctx + 2:
        return None
    parts = [prev_x[ok]]
    if n_ctx:
        parts.append(curr_u[ok])
    parts.append(np.ones((int(ok.sum()), 1)))
    design = np.hstack(parts)
    reg = np.diag([ridge] * (n_sig + n_ctx) + [0.0])
    weights = np.linalg.solve(design.T @ design + reg, design.T @ curr_x[ok]).T
    a_mat = weights[:, :n_sig]
    b_mat = weights[:, n_sig : n_sig + n_ctx]
    intercept = weights[:, -1]
    return a_mat, b_mat, intercept


class StaticVarxDeviation(StreamingDetector):
    """VARX(1) residual-correlation detector (static reference, exogenous mean control)."""

    def __init__(
        self,
        config: VarxConfig | None = None,
        channels: Sequence[Channel] = (),
        *,
        exogenous_shift: Mapping[str, npt.NDArray[np.float64]] | None = None,
    ) -> None:
        self._config = config or VarxConfig()
        super().__init__("m2x-varx-residual", channels)
        self._exogenous_shift = dict(exogenous_shift) if exogenous_shift else None
        self._train_sig = np.empty((0, 0))
        self._train_ctx = np.empty((0, 0))
        self._n_train = 0
        self._sig_buf: RowBuffer | None = None
        self._ctx_buf: RowBuffer | None = None
        self._a: Matrix | None = None
        self._b: Matrix | None = None
        self._c: Matrix | None = None
        self._ref_corr: Matrix | None = None
        self._n_ctx = 0

    def config(self) -> Mapping[str, object]:
        return {
            "detector": self.detector_id,
            **asdict(self._config),
            "pretrained_exogenous": self._exogenous_shift is not None,
        }

    def _on_start(self, n_channels: int) -> None:
        self._n_ctx = int(self._context_index.size)
        self._train_sig = np.empty((self._config.train_rows, n_channels))
        self._train_ctx = np.empty((self._config.train_rows, self._n_ctx))
        self._sig_buf = RowBuffer(self._config.window + 1, n_channels)
        if self._n_ctx > 0:
            self._ctx_buf = RowBuffer(self._config.window + 1, self._n_ctx)

    def _residuals(self, sigs: Matrix, ctxs: Matrix) -> Matrix:
        assert self._a is not None
        assert self._b is not None
        assert self._c is not None
        pred = sigs[:-1] @ self._a.T + self._c[None, :]
        if self._n_ctx > 0:
            pred = pred + ctxs[1:] @ self._b.T
        return np.asarray(sigs[1:] - pred, dtype=np.float64)

    def _fit(self) -> None:
        cfg = self._config
        if self._exogenous_shift is not None and self._n_ctx > 0:
            # Estimate exogenous shift B in this run's signal units from historical beta,
            # then fit A and c on the context-adjusted training prefix.
            stds = np.nanstd(self._train_sig, axis=0)
            stds = np.where(stds < 1e-12, 1.0, stds)
            b_mat = np.zeros((len(self._signal_ids), self._n_ctx), dtype=np.float64)
            for idx, cid in enumerate(self._signal_ids):
                if cid in self._exogenous_shift:
                    b_mat[idx] = self._exogenous_shift[cid] * stds[idx]
            adjusted = self._train_sig - self._train_ctx @ b_mat.T
            fitted = _fit_varx1(adjusted, np.empty((cfg.train_rows, 0)), cfg.ridge)
            if fitted is None:
                raise ValueError("the training prefix has too few complete rows to fit VARX")
            a_mat, _, intercept = fitted
            # Because x[t] - B u[t] = A (x[t-1] - B u[t-1]) + c + e[t], on constant-mode
            # segments the effective shift is (I - A) B u[t].
            self._a = a_mat
            self._b = (np.eye(a_mat.shape[0]) - a_mat) @ b_mat
            self._c = intercept
        else:
            fitted = _fit_varx1(self._train_sig, self._train_ctx, cfg.ridge)
            if fitted is None:
                raise ValueError("the training prefix has too few complete rows to fit VARX")
            self._a, self._b, self._c = fitted
        res = self._residuals(self._train_sig, self._train_ctx)
        self._ref_corr = correlation_matrix(res, cfg.min_rows)
        if self._ref_corr is None:
            raise ValueError("the training prefix gives no usable residual correlation")

    def _process_row(
        self, step: int, row: npt.NDArray[np.float64], context: npt.NDArray[np.float64]
    ) -> Iterable[Hit]:
        cfg = self._config
        assert self._sig_buf is not None
        if self._n_train < cfg.train_rows:
            self._train_sig[self._n_train] = row
            if self._n_ctx > 0:
                self._train_ctx[self._n_train] = context
            self._n_train += 1
            self._sig_buf.push(row)
            if self._ctx_buf is not None:
                self._ctx_buf.push(context)
            if self._n_train == cfg.train_rows:
                self._fit()
            return []
        self._sig_buf.push(row)
        if self._ctx_buf is not None:
            self._ctx_buf.push(context)
        if (step + 1) % cfg.stride != 0 or self._sig_buf.size < cfg.window + 1:
            return []
        sigs = self._sig_buf.last(cfg.window + 1)
        ctxs = (
            self._ctx_buf.last(cfg.window + 1)
            if self._ctx_buf is not None
            else np.empty((cfg.window + 1, 0))
        )
        curr_corr = correlation_matrix(self._residuals(sigs, ctxs), cfg.min_rows)
        assert self._ref_corr is not None
        if curr_corr is None:
            return []
        score = np.abs(curr_corr - self._ref_corr)
        hits: list[Hit] = []
        for i, j in zip(*np.triu_indices(score.shape[0], k=1), strict=True):
            if score[i, j] >= cfg.report_threshold:
                hits.append(("relation", (int(i), int(j)), float(score[i, j])))
        return hits
