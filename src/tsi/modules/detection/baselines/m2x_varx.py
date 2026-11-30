"""VARX static comparator: VAR(1) with exogenous context input and static residual correlation.

Implements protocol amendment A3a / backlog D-03 (stand-in for the exogenous-input dynamics idea
of ODMDwC). Uses a unified residual parameterization:

    e[t] = x[t] - A x[t-1] - B_0 u[t] - B_1 u[t-1] - c

so pretrained exogenous shifts (``B_0 = B``, ``B_1 = -A B``) cancel abrupt mode jumps cleanly on
the switch step without leaving an uncancelled ``A B (u[t] - u[t-1])`` spike. Note: when the
context jumps instantaneously while the underlying process ramps (``transition_steps > 0``),
a static offset ``B`` cannot cancel the lagged plant ramp by construction.

Key robustness improvements (from EGM critical review):
* ``ExogenousShiftReference`` carries explicit ``signal_ids`` and ``context_ids`` (immune to
  column reordering; raises clearly on unknown channel IDs instead of silently zeroing ``B``).
* ``estimate_exogenous_shift()`` uses seasonality-resistant innovation-MAD scaling and per-run
  centering whenever fit batches contain within-run context variation (identifiable on unpaired
  runs; switch-free C0/C1 batches still require paired baseline means).
* Huber-IRLS robust regression and winsorized residual correlation protect the training prefix
  against isolated spikes/glitches without auto-rejecting legitimate regimes.
* NaN-tolerant per-target VARX fitting (with explicit intercept) and context-adjusted causal lag
  imputation survive ``S6`` missingness without crashing or overfitting.
* ``ValueType.CATEGORICAL`` context channels are dummy-encoded (dropping the lowest level to avoid
  collinearity with ``c``) so 3+ operating modes are not forced onto a linear progression.
* ``BaselineDiagnostics`` surfaces non-blocking data-quality warnings (stuck channels, spikes,
  missingness, missing context variation, design conditioning) for commissioning review.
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
from tsi.shared.domain.model import Channel, ChannelRole, ObservationBatch, ValueType

_MAD_NORM = 0.6744897501960817


@dataclass(frozen=True)
class VarxConfig:
    train_rows: int = 500
    window: int = 200
    stride: int = 5
    min_rows: int = 50
    ridge: float = 1e-4
    robust: bool = True
    huber_k: float = 2.5
    report_threshold: float = 0.1


@dataclass(frozen=True)
class BaselineDiagnostics:
    """Non-blocking commissioning diagnostics of the training prefix."""

    n_rows: int
    missing_fraction: float
    constant_signals: tuple[str, ...]
    outlier_fraction_max: float
    context_has_variation: bool
    design_condition_number: float | None
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class ExogenousShiftReference:
    """Named, scale-invariant exogenous shift slopes (in innovation-MAD signal units)."""

    signal_ids: tuple[str, ...]
    context_ids: tuple[str, ...]
    betas: Matrix  # shape (len(signal_ids), n_encoded_context_cols)
    categorical_levels: Mapping[str, tuple[float, ...]]

    def align(
        self,
        signal_ids: tuple[str, ...],
        context_ids: tuple[str, ...],
    ) -> tuple[Matrix, dict[str, tuple[float, ...]]]:
        """Reorder ``betas`` to match the stream's exact signal and context channel IDs."""
        if set(signal_ids) != set(self.signal_ids):
            missing = sorted(set(signal_ids) - set(self.signal_ids))
            raise ValueError(f"exogenous shift reference missing signal channels: {missing}")
        if set(context_ids) != set(self.context_ids):
            missing = sorted(set(context_ids) - set(self.context_ids))
            raise ValueError(f"exogenous shift reference missing context channels: {missing}")

        sig_pos = {cid: i for i, cid in enumerate(self.signal_ids)}
        row_idx = np.array([sig_pos[cid] for cid in signal_ids], dtype=np.intp)

        # Map each context channel to its slice of encoded columns in self.betas.
        col_slices: dict[str, slice] = {}
        offset = 0
        for cid in self.context_ids:
            levels = self.categorical_levels.get(cid)
            width = max(len(levels) - 1, 1) if levels is not None else 1
            col_slices[cid] = slice(offset, offset + width)
            offset += width

        ordered_cols: list[Matrix] = []
        aligned_levels: dict[str, tuple[float, ...]] = {}
        for cid in context_ids:
            ordered_cols.append(self.betas[row_idx, col_slices[cid]])
            if cid in self.categorical_levels:
                aligned_levels[cid] = self.categorical_levels[cid]
        aligned = np.hstack(ordered_cols) if ordered_cols else np.empty((len(signal_ids), 0))
        return np.asarray(aligned, dtype=np.float64), aligned_levels


def _innovation_scale(series: npt.NDArray[np.float64]) -> float:
    """Seasonality- and outlier-resistant scale estimate via ``MAD(diff(series))``."""
    diffs = np.diff(series)
    finite = diffs[~np.isnan(diffs)]
    if finite.size >= 10:
        mad = float(np.median(np.abs(finite - np.median(finite)))) / _MAD_NORM
        if mad >= 1e-12:
            return mad
    valid = series[~np.isnan(series)]
    if valid.size >= 2:
        mad = float(np.median(np.abs(valid - np.median(valid)))) / _MAD_NORM
        if mad >= 1e-12:
            return mad
        std = float(np.std(valid))
        if std >= 1e-12:
            return std
    return 1.0


def _encode_contexts(
    raw_ctx: Matrix,
    context_ids: tuple[str, ...],
    categorical_levels: Mapping[str, tuple[float, ...]],
) -> Matrix:
    """Encode context columns: dummy columns (dropping lowest level) for categorical channels,
    raw numeric values otherwise."""
    if raw_ctx.shape[1] == 0:
        return np.empty((raw_ctx.shape[0], 0), dtype=np.float64)
    cols: list[npt.NDArray[np.float64]] = []
    for idx, cid in enumerate(context_ids):
        col = raw_ctx[:, idx]
        levels = categorical_levels.get(cid)
        if levels is not None and len(levels) >= 2:
            nan_mask = np.isnan(col)
            for lvl in levels[1:]:
                enc = (np.round(col) == round(lvl)).astype(np.float64)
                enc[nan_mask] = np.nan
                cols.append(enc[:, None])
        else:
            cols.append(col[:, None])
    return np.hstack(cols)


def _huber_ridge_solve(
    design: Matrix,
    target: npt.NDArray[np.float64],
    reg_diag: npt.NDArray[np.float64],
    *,
    robust: bool,
    huber_k: float,
    n_iter: int = 5,
) -> npt.NDArray[np.float64]:
    """Ridge regression with optional Huber IRLS weighting (pure NumPy)."""
    reg = np.diag(reg_diag)
    weights = np.linalg.solve(design.T @ design + reg, design.T @ target)
    if not robust or design.shape[0] < design.shape[1] + 5:
        return np.asarray(weights, dtype=np.float64)
    for _ in range(n_iter):
        res = target - design @ weights
        scale = float(np.median(np.abs(res - np.median(res)))) / _MAD_NORM
        if scale < 1e-12:
            break
        threshold = huber_k * scale
        abs_r = np.abs(res)
        w = np.where(abs_r <= threshold, 1.0, threshold / np.maximum(abs_r, 1e-12))
        dw = design * w[:, None]
        weights = np.linalg.solve(dw.T @ design + reg, dw.T @ target)
    return np.asarray(weights, dtype=np.float64)


def _robust_winsorize(matrix: Matrix, k: float = 4.0) -> Matrix:
    """Clip extreme per-column residual outliers (beyond ``k`` MADs) before computing reference
    correlation so isolated training spikes do not destroy ``_ref_corr``."""
    out = matrix.copy()
    for col in range(out.shape[1]):
        vals = out[:, col]
        finite = ~np.isnan(vals)
        if int(finite.sum()) < 10:
            continue
        med = float(np.median(vals[finite]))
        mad = float(np.median(np.abs(vals[finite] - med))) / _MAD_NORM
        if mad < 1e-12:
            continue
        lim = k * mad
        out[finite, col] = np.clip(vals[finite], med - lim, med + lim)
    return out


def estimate_exogenous_shift(
    batches: Sequence[ObservationBatch],
    channels: Sequence[Channel],
    *,
    robust: bool = True,
    huber_k: float = 2.5,
) -> ExogenousShiftReference:
    """Estimate scale-invariant exogenous shift slopes across clean reference batches.

    Normalizes every segment by its own seasonality- and spike-resistant innovation-MAD scale
    (eliminating high-scale seed dominance). When fit batches contain within-run context variation
    (e.g., mode switches or load sweeps), centers signals and contexts **per run** so arbitrary
    per-run offsets cancel even on unpaired runs. On switch-free runs (``C0``/``C1``), pools across
    runs under a shared intercept (requires paired baseline means across modes).
    """
    roles = {c.id: c.role for c in channels}
    vtypes = {c.id: c.value_type for c in channels}
    signal_ids: tuple[str, ...] | None = None
    context_ids: tuple[str, ...] | None = None

    # First pass: collect canonical signal/context IDs and categorical levels across batches.
    cat_level_sets: dict[str, set[float]] = {}
    raw_segments: list[tuple[Matrix, Matrix]] = []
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
        cur_sigs = tuple(batch.channel_ids[i] for i in sig_idx)
        cur_ctxs = tuple(batch.channel_ids[i] for i in ctx_idx)
        if signal_ids is None:
            signal_ids = cur_sigs
            context_ids = cur_ctxs
        else:
            assert context_ids is not None
            if set(cur_sigs) != set(signal_ids) or set(cur_ctxs) != set(context_ids):
                raise ValueError(
                    "all reference batches must share the same signal/context channels"
                )
            sig_idx = [batch.channel_ids.index(cid) for cid in signal_ids]
            ctx_idx = [batch.channel_ids.index(cid) for cid in context_ids]
        sig_vals = batch.values[:, sig_idx]
        ctx_vals = batch.values[:, ctx_idx]
        for j, cid in enumerate(context_ids):
            if vtypes.get(cid) is ValueType.CATEGORICAL:
                finite = ctx_vals[:, j][~np.isnan(ctx_vals[:, j])]
                cat_level_sets.setdefault(cid, set()).update(
                    float(round(v)) for v in np.unique(finite)
                )
        raw_segments.append((sig_vals, ctx_vals))

    if signal_ids is None or context_ids is None or not raw_segments:
        raise ValueError("could not estimate exogenous shift from the supplied batches")

    categorical_levels = {
        cid: tuple(sorted(levels)) for cid, levels in cat_level_sets.items() if len(levels) >= 2
    }

    encoded_segments = [
        (sig_vals, _encode_contexts(ctx_vals, context_ids, categorical_levels))
        for sig_vals, ctx_vals in raw_segments
    ]
    n_enc = encoded_segments[0][1].shape[1]
    has_within_variation = any(
        bool(np.any(np.nanmax(u, axis=0) - np.nanmin(u, axis=0) > 1e-12))
        for _, u in encoded_segments
        if u.shape[0] > 1 and n_enc > 0
    )

    betas = np.zeros((len(signal_ids), n_enc), dtype=np.float64)
    for s_idx in range(len(signal_ids)):
        ys_list: list[npt.NDArray[np.float64]] = []
        us_list: list[Matrix] = []
        for sig_vals, enc_u in encoded_segments:
            col = sig_vals[:, s_idx]
            ok = ~np.isnan(col) & ~np.isnan(enc_u).any(axis=1)
            if int(ok.sum()) < 10:
                continue
            y_ok = col[ok]
            u_ok = enc_u[ok]
            scale = _innovation_scale(col)
            y_norm = y_ok / scale
            if has_within_variation:
                y_norm = y_norm - float(np.median(y_norm))
                u_ok = u_ok - np.mean(u_ok, axis=0, keepdims=True)
            ys_list.append(y_norm)
            us_list.append(u_ok)
        if not ys_list:
            continue
        y_all = np.concatenate(ys_list)
        u_all = np.vstack(us_list)
        if has_within_variation:
            design = u_all
            reg_diag = np.full(n_enc, 1e-4, dtype=np.float64)
            w = _huber_ridge_solve(design, y_all, reg_diag, robust=robust, huber_k=huber_k)
            betas[s_idx] = w
        else:
            design = np.column_stack([u_all, np.ones(u_all.shape[0])])
            reg_diag = np.array([1e-4] * n_enc + [0.0], dtype=np.float64)
            w = _huber_ridge_solve(design, y_all, reg_diag, robust=robust, huber_k=huber_k)
            betas[s_idx] = w[:-1]

    return ExogenousShiftReference(
        signal_ids=signal_ids,
        context_ids=context_ids,
        betas=betas,
        categorical_levels=categorical_levels,
    )


def _col_medians(matrix: Matrix) -> npt.NDArray[np.float64]:
    out = np.zeros(matrix.shape[1], dtype=np.float64)
    for j in range(matrix.shape[1]):
        finite = matrix[:, j][~np.isnan(matrix[:, j])]
        if finite.size > 0:
            out[j] = float(np.median(finite))
    return out


def _fit_varx1(
    signals: Matrix,
    contexts: Matrix,
    ridge: float,
    *,
    include_lagged_context: bool = False,
    robust: bool = True,
    huber_k: float = 2.5,
) -> tuple[Matrix, Matrix, Matrix, Matrix, float | None] | None:
    """Fit ``x[t] = A x[t-1] + B_0 u[t] + B_1 u[t-1] + c + e[t]`` with NaN/GM robustness.

    When ``robust=True``, clips extreme additive-outlier predictors in ``prev_x`` (> 5 MAD) so an
    additive spike at ``t`` cannot act as a high-leverage point at ``t+1`` (Mallows GM protection)
    before Huber IRLS solves each target equation.
    Returns ``(A, B_0, B_1, c, condition_number)`` or ``None`` if insufficient data exists.
    """
    prev_x = _robust_winsorize(signals[:-1], k=5.0) if robust else signals[:-1]
    curr_x = signals[1:]
    prev_u, curr_u = contexts[:-1], contexts[1:]
    n_rows = prev_x.shape[0]
    n_sig, n_ctx = signals.shape[1], contexts.shape[1]
    use_lag_u = include_lagged_context and n_ctx > 0
    n_u_cols = (2 * n_ctx) if use_lag_u else n_ctx
    n_params = n_sig + n_u_cols + 1

    ok_u = (
        np.ones(n_rows, dtype=bool)
        if n_ctx == 0
        else ~(
            np.isnan(curr_u).any(axis=1) | (np.isnan(prev_u).any(axis=1) if use_lag_u else False)
        )
    )
    ok_all = ~(np.isnan(prev_x).any(axis=1) | np.isnan(curr_x).any(axis=1)) & ok_u
    min_complete = max(n_params + 1, min(n_rows // 2, 5 * n_params))

    a_mat = np.zeros((n_sig, n_sig), dtype=np.float64)
    b0_mat = np.zeros((n_sig, n_ctx), dtype=np.float64)
    b1_mat = np.zeros((n_sig, n_ctx), dtype=np.float64)
    intercept = np.zeros(n_sig, dtype=np.float64)
    reg_diag = np.array([ridge] * (n_sig + n_u_cols) + [0.0], dtype=np.float64)
    cond: float | None = None

    if int(ok_all.sum()) >= min_complete:
        parts = [prev_x[ok_all]]
        if n_ctx:
            parts.append(curr_u[ok_all])
            if use_lag_u:
                parts.append(prev_u[ok_all])
        parts.append(np.ones((int(ok_all.sum()), 1)))
        design = np.hstack(parts)
        cond = float(np.linalg.cond(design.T @ design + np.diag(reg_diag)))
        for j in range(n_sig):
            w = _huber_ridge_solve(
                design, curr_x[ok_all, j], reg_diag, robust=robust, huber_k=huber_k
            )
            a_mat[j] = w[:n_sig]
            if n_ctx:
                b0_mat[j] = w[n_sig : n_sig + n_ctx]
                if use_lag_u:
                    b1_mat[j] = w[n_sig + n_ctx : n_sig + 2 * n_ctx]
            intercept[j] = w[-1]
        return a_mat, b0_mat, b1_mat, intercept, cond

    # NaN-tolerant per-target fallback (preserves explicit intercept c and avoids overfitting).
    sig_meds = _col_medians(signals)
    ctx_meds = _col_medians(contexts) if n_ctx else np.empty(0)
    prev_x_imp = np.where(np.isnan(prev_x), sig_meds[None, :], prev_x)
    curr_u_imp = np.where(np.isnan(curr_u), ctx_meds[None, :], curr_u) if n_ctx else curr_u
    prev_u_imp = np.where(np.isnan(prev_u), ctx_meds[None, :], prev_u) if n_ctx else prev_u
    reg_fb = np.array([max(ridge, 1e-3)] * (n_sig + n_u_cols) + [0.0], dtype=np.float64)
    any_fitted = False

    for j in range(n_sig):
        valid = ~np.isnan(curr_x[:, j]) & ~np.isnan(prev_x[:, j])
        if int(valid.sum()) < n_params + 1:
            continue
        parts = [prev_x_imp[valid]]
        if n_ctx:
            parts.append(curr_u_imp[valid])
            if use_lag_u:
                parts.append(prev_u_imp[valid])
        parts.append(np.ones((int(valid.sum()), 1)))
        design = np.hstack(parts)
        w = _huber_ridge_solve(design, curr_x[valid, j], reg_fb, robust=robust, huber_k=huber_k)
        a_mat[j] = w[:n_sig]
        if n_ctx:
            b0_mat[j] = w[n_sig : n_sig + n_ctx]
            if use_lag_u:
                b1_mat[j] = w[n_sig + n_ctx : n_sig + 2 * n_ctx]
        intercept[j] = w[-1]
        any_fitted = True

    if not any_fitted:
        return None
    return a_mat, b0_mat, b1_mat, intercept, cond


def diagnose_training_window(
    signals: Matrix,
    contexts: Matrix,
    signal_ids: tuple[str, ...],
    cond: float | None,
) -> BaselineDiagnostics:
    """Compute non-blocking data-quality diagnostics for commissioning transparency."""
    n_rows = int(signals.shape[0])
    missing_frac = float(np.isnan(signals).mean()) if signals.size else 0.0
    constant: list[str] = []
    max_outlier_frac = 0.0
    for j, cid in enumerate(signal_ids):
        col = signals[:, j]
        finite = col[~np.isnan(col)]
        if finite.size < 2 or float(np.std(finite)) < 1e-12:
            constant.append(cid)
            continue
        diffs = np.diff(finite)
        if diffs.size >= 5:
            med = float(np.median(diffs))
            mad = float(np.median(np.abs(diffs - med))) / _MAD_NORM
            if mad >= 1e-12:
                frac = float(np.mean(np.abs(diffs - med) > 5.0 * mad))
                max_outlier_frac = max(max_outlier_frac, frac)
    ctx_var = bool(
        contexts.shape[1] > 0
        and np.any(np.nanmax(contexts, axis=0) - np.nanmin(contexts, axis=0) > 1e-12)
    )
    warnings: list[str] = []
    if constant:
        warnings.append(f"constant/stuck signal channels in training prefix: {constant}")
    if missing_frac > 0.10:
        warnings.append(f"high missingness in training prefix: {missing_frac:.1%}")
    if max_outlier_frac > 0.02:
        warnings.append(f"elevated spike/outlier rate in training prefix: {max_outlier_frac:.1%}")
    if contexts.shape[1] > 0 and not ctx_var:
        warnings.append(
            "context channels are constant in training prefix (B unidentifiable online)"
        )
    if cond is not None and cond > 1e6:
        warnings.append(f"ill-conditioned VARX design matrix (cond={cond:.2e})")
    return BaselineDiagnostics(
        n_rows=n_rows,
        missing_fraction=missing_frac,
        constant_signals=tuple(constant),
        outlier_fraction_max=max_outlier_frac,
        context_has_variation=ctx_var,
        design_condition_number=cond,
        warnings=tuple(warnings),
    )


class StaticVarxDeviation(StreamingDetector):
    """VARX(1) residual-correlation detector (static reference, exogenous mean control)."""

    def __init__(
        self,
        config: VarxConfig | None = None,
        channels: Sequence[Channel] = (),
        *,
        exogenous_shift: ExogenousShiftReference
        | Mapping[str, npt.NDArray[np.float64]]
        | None = None,
    ) -> None:
        self._config = config or VarxConfig()
        super().__init__("m2x-varx-residual", channels)
        self._vtypes = {c.id: c.value_type for c in channels}
        self._exogenous_shift = exogenous_shift
        self._context_ids: tuple[str, ...] = ()
        self._categorical_levels: dict[str, tuple[float, ...]] = {}
        self._train_sig = np.empty((0, 0))
        self._train_ctx = np.empty((0, 0))
        self._n_train = 0
        self._sig_buf: RowBuffer | None = None
        self._ctx_buf: RowBuffer | None = None
        self._a: Matrix | None = None
        self._b0: Matrix | None = None
        self._b1: Matrix | None = None
        self._c: Matrix | None = None
        self._ref_corr: Matrix | None = None
        self._n_ctx = 0
        self._diagnostics: BaselineDiagnostics | None = None

    @property
    def training_diagnostics(self) -> BaselineDiagnostics | None:
        """Non-blocking diagnostics recorded when ``_fit()`` completes."""
        return self._diagnostics

    def config(self) -> Mapping[str, object]:
        return {
            "detector": self.detector_id,
            **asdict(self._config),
            "pretrained_exogenous": self._exogenous_shift is not None,
        }

    def _on_start(self, n_channels: int) -> None:
        assert self._channel_ids is not None
        self._n_ctx = int(self._context_index.size)
        self._context_ids = tuple(self._channel_ids[i] for i in self._context_index)
        self._train_sig = np.empty((self._config.train_rows, n_channels))
        self._train_ctx = np.empty((self._config.train_rows, self._n_ctx))
        self._sig_buf = RowBuffer(self._config.window + 1, n_channels)
        if self._n_ctx > 0:
            self._ctx_buf = RowBuffer(self._config.window + 1, self._n_ctx)

    def _encode_ctx(self, raw_ctx: Matrix) -> Matrix:
        return _encode_contexts(raw_ctx, self._context_ids, self._categorical_levels)

    def _fill_ctx_causal(self, ctxs: Matrix) -> Matrix:
        """Causally carry forward missing context entries (falling back to 0.0)."""
        if ctxs.shape[1] == 0 or not np.isnan(ctxs).any():
            return ctxs
        filled = ctxs.copy()
        for t in range(filled.shape[0]):
            miss = np.isnan(filled[t])
            if np.any(miss):
                filled[t, miss] = filled[t - 1, miss] if t > 0 else 0.0
        return filled

    def _residuals(self, sigs: Matrix, raw_ctxs: Matrix) -> Matrix:
        """Unified exact residual: ``x[t] - A x[t-1] - B_0 u[t] - B_1 u[t-1] - c``.

        When NaNs exist in ``sigs``, applies causal damped carry-forward on the context-adjusted
        lagged signals so a single missing channel does not poison all other channels, while
        keeping ``res[t, j] = NaN`` whenever ``sigs[t, j]`` itself is missing.
        """
        assert self._a is not None
        assert self._b0 is not None
        assert self._b1 is not None
        assert self._c is not None
        enc_u = self._fill_ctx_causal(self._encode_ctx(raw_ctxs))
        has_u = enc_u.shape[1] > 0

        if not np.isnan(sigs).any():
            pred = sigs[:-1] @ self._a.T + self._c[None, :]
            if has_u:
                pred = pred + enc_u[1:] @ self._b0.T + enc_u[:-1] @ self._b1.T
            return np.asarray(sigs[1:] - pred, dtype=np.float64)

        # Context-adjusted causal carry-forward for missing lags (EGM Goldfish fix).
        shift = enc_u @ self._b0.T if has_u else np.zeros_like(sigs)
        adj = sigs - shift
        adj_meds = _col_medians(adj)
        diag = np.clip(np.diag(self._a), -0.99, 0.99)
        prev_adj = adj[:-1].copy()
        for t in range(prev_adj.shape[0]):
            miss = np.isnan(prev_adj[t])
            if np.any(miss):
                if t > 0:
                    prev_adj[t, miss] = adj_meds[miss] + diag[miss] * (
                        prev_adj[t - 1, miss] - adj_meds[miss]
                    )
                else:
                    prev_adj[t, miss] = adj_meds[miss]
        prev_filled = prev_adj + (shift[:-1] if has_u else 0.0)
        pred = prev_filled @ self._a.T + self._c[None, :]
        if has_u:
            pred = pred + enc_u[1:] @ self._b0.T + enc_u[:-1] @ self._b1.T
        res = sigs[1:] - pred
        res[np.isnan(sigs[1:])] = np.nan
        return np.asarray(res, dtype=np.float64)

    def _fit(self) -> None:
        cfg = self._config
        cond: float | None = None

        if self._exogenous_shift is not None and self._n_ctx > 0:
            if isinstance(self._exogenous_shift, ExogenousShiftReference):
                betas, aligned_levels = self._exogenous_shift.align(
                    self._signal_ids, self._context_ids
                )
                self._categorical_levels = aligned_levels
            else:
                missing = [cid for cid in self._signal_ids if cid not in self._exogenous_shift]
                if missing:
                    raise ValueError(f"exogenous shift mapping missing signal channels: {missing}")
                betas = np.vstack([self._exogenous_shift[cid] for cid in self._signal_ids])
                self._categorical_levels = {}

            scales = np.array(
                [_innovation_scale(self._train_sig[:, j]) for j in range(len(self._signal_ids))],
                dtype=np.float64,
            )
            b_mat = betas * scales[:, None]
            enc_u = self._fill_ctx_causal(self._encode_ctx(self._train_ctx))
            adjusted = self._train_sig - enc_u @ b_mat.T
            fitted = _fit_varx1(
                adjusted,
                np.empty((cfg.train_rows, 0)),
                cfg.ridge,
                robust=cfg.robust,
                huber_k=cfg.huber_k,
            )
            if fitted is None:
                raise ValueError("the training prefix has too few valid rows to fit VARX")
            a_mat, _, _, intercept, cond = fitted
            # Exact algebra of x[t] - B u[t] = A (x[t-1] - B u[t-1]) + c + e[t]:
            # x[t] = A x[t-1] + B u[t] - A B u[t-1] + c + e[t]  ->  B_0 = B, B_1 = -A B.
            self._a = a_mat
            self._b0 = b_mat
            self._b1 = -(a_mat @ b_mat)
            self._c = intercept
        else:
            # Discover categorical levels observed in the training prefix.
            self._categorical_levels = {}
            for j, cid in enumerate(self._context_ids):
                if self._vtypes.get(cid) is ValueType.CATEGORICAL:
                    finite = self._train_ctx[:, j][~np.isnan(self._train_ctx[:, j])]
                    levels = tuple(sorted({float(round(v)) for v in np.unique(finite)}))
                    if len(levels) >= 2:
                        self._categorical_levels[cid] = levels
            enc_u = self._encode_ctx(self._train_ctx)
            has_u_var = bool(
                enc_u.shape[1] > 0
                and np.any(np.nanmax(enc_u, axis=0) - np.nanmin(enc_u, axis=0) > 1e-12)
            )
            fitted = _fit_varx1(
                self._train_sig,
                enc_u,
                cfg.ridge,
                include_lagged_context=has_u_var,
                robust=cfg.robust,
                huber_k=cfg.huber_k,
            )
            if fitted is None:
                raise ValueError("the training prefix has too few valid rows to fit VARX")
            self._a, self._b0, self._b1, self._c, cond = fitted

        self._diagnostics = diagnose_training_window(
            self._train_sig, self._train_ctx, self._signal_ids, cond
        )
        res = self._residuals(self._train_sig, self._train_ctx)
        if cfg.robust:
            res = _robust_winsorize(res)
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
