"""Experiment E2: RQ1, RQ1b, RQ3 and Gate 4 verdict (protocol v1.0 + A2, A3, A5, A6).

Run from the repository root:  uv run python experiments/e2/run.py
Writes experiments/e2/results/manifest.json, verdict.json, and results.md.
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import numpy as np

from tsi.bootstrap.wiring import (
    baseline_factories,
    c0_clean,
    c1_clean,
    make_runner,
    make_simulator,
    s2_regime_changes,
    s3a_faults_in_stable_regimes,
    s3b_fault_at_regime_change,
)
from tsi.modules.detection.baselines import (
    StaticVarxDeviation,
    VarxConfig,
    estimate_exogenous_shift,
)
from tsi.modules.detection.candidates import (
    ModeConditionedRelationDetector,
    ModeRelationConfig,
    fit_mode_references,
)
from tsi.modules.detection.contracts import Detector
from tsi.modules.evaluation.application.stats import (
    paired_difference_ci,
    pooled_ratio_ci,
)
from tsi.modules.evaluation.contracts import ExperimentSettings, RunManifest, RunResult
from tsi.shared.domain.model import Channel

FIT_SEEDS = range(201, 206)  # A6d: strictly disjoint from calibration and evaluation
CAL_SEEDS = range(101, 111)  # A5b: clean calibration runs
EVAL_SEEDS = range(1, 31)  # protocol section 2: 30 seeds
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]

DetectorFactory = Callable[[Sequence[Channel]], Detector]


def code_revision() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=REPO, check=True
        )
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unversioned (no git repository)"


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _strict(runs: Sequence[RunResult], detector_id: str) -> list[dict[str, float | None]]:
    out: list[dict[str, float | None]] = []
    for r in runs:
        d = next(res for res in r.results if res.detector_id == detector_id)
        p = d.strict
        out.append(
            {
                "f1": p.f1 if p.f1 is not None else 0.0,
                "recall": p.recall,
                "detected": float(p.n_detected),
                "events": float(p.n_events),
                "far": p.far_per_1000,
                "far_rc": p.far_rc,
                "delay": p.median_delay_steps,
                "arl0": p.arl0_steps,
                "arl1": p.arl1_steps,
            }
        )
    return out


def _fmt(v: float | None, digits: int = 3) -> str:
    return "-" if v is None else f"{v:.{digits}f}"


def main(
    eval_seeds: Sequence[int] = EVAL_SEEDS,
    cal_seeds: Sequence[int] = CAL_SEEDS,
    fit_seeds: Sequence[int] = FIT_SEEDS,
    out: Path | None = None,
) -> dict[str, object]:
    settings = ExperimentSettings()
    runner = make_runner()
    simulator = make_simulator()

    # 1. Fit clean historical references on disjoint fit seeds (A6d, ADR-0014).
    fit_runs = [simulator.generate(spec) for s in fit_seeds for spec in (c0_clean(s), c1_clean(s))]
    channels = fit_runs[0].channels
    mode_ref = fit_mode_references([r.observations for r in fit_runs], channels)
    exog_shift = estimate_exogenous_shift([r.observations for r in fit_runs], channels)

    base = baseline_factories()
    factories: dict[str, DetectorFactory] = {
        **base,
        "varx": lambda ch: StaticVarxDeviation(
            VarxConfig(), channels=ch, exogenous_shift=exog_shift
        ),
        "m3": lambda ch: ModeConditionedRelationDetector(
            ModeRelationConfig(), channels=ch, reference=mode_ref
        ),
        "m3_no_ctx": lambda ch: ModeConditionedRelationDetector(
            ModeRelationConfig(use_context=False), channels=ch, reference=mode_ref
        ),
    }
    ids = {name: fac(()).detector_id for name, fac in factories.items()}

    # 2. Calibrate thresholds on clean calibration seeds (A5b): static on C0, M3 on C0+C1.
    c0_specs = [c0_clean(s) for s in cal_seeds]
    c01_specs = [spec for s in cal_seeds for spec in (c0_clean(s), c1_clean(s))]
    static_factories = [factories[k] for k in ("m0", "m1", "m2", "m2r", "varx", "m3_no_ctx")]
    th_static = runner.calibrate(c0_specs, static_factories, settings)
    th_m3 = runner.calibrate(c01_specs, [factories["m3"]], settings)
    thresholds = {**th_static, **th_m3}

    # 3. Context-to-fault leakage check (ADR-0013).
    s3a_specs = [s3a_faults_in_stable_regimes(s) for s in eval_seeds]
    s3b_specs = [s3b_fault_at_regime_change(s) for s in eval_seeds]
    s3a_ctx_auc = runner.context_leakage_auroc(s3a_specs)
    s3b_ctx_auc = runner.context_leakage_auroc(s3b_specs)

    # 4. Run calibrated evaluation across S2, S2-ramp, S3a, S3b.
    all_factories = list(factories.values())
    s2_runs = [
        runner.run_calibrated(s2_regime_changes(s), all_factories, thresholds, settings)
        for s in eval_seeds
    ]
    s2_ramp_runs = [
        runner.run_calibrated(
            s2_regime_changes(s, transition_steps=50), all_factories, thresholds, settings
        )
        for s in eval_seeds
    ]
    s3a_runs = [
        runner.run_calibrated(spec, all_factories, thresholds, settings) for spec in s3a_specs
    ]
    s3b_runs = [
        runner.run_calibrated(spec, all_factories, thresholds, settings) for spec in s3b_specs
    ]

    # 5. Evaluate pre-registered criteria (Protocol section 5 + A2 + A3 + A5 + A6).
    # Strongest static baseline among M2, M2r, VARX by combined S3a+S3b mean F1.
    s3_all = s3a_runs + s3b_runs
    static_candidates = ("m2", "m2r", "varx")
    strongest_name = max(
        static_candidates,
        key=lambda k: float(np.mean([row["f1"] or 0.0 for row in _strict(s3_all, ids[k])])),
    )
    strongest_id = ids[strongest_name]
    m3_id = ids["m3"]
    abl_id = ids["m3_no_ctx"]

    # RQ1 / H1: FAR-RC on S2, delay and recall on S3a+S3b.
    s2_m3_far_rc = [float(r["far_rc"] or 0.0) for r in _strict(s2_runs, m3_id)]
    s2_base_far_rc = [float(r["far_rc"] or 0.0) for r in _strict(s2_runs, strongest_id)]
    s2_abl_far_rc = [float(r["far_rc"] or 0.0) for r in _strict(s2_runs, abl_id)]
    far_rc_diff = paired_difference_ci(s2_base_far_rc, s2_m3_far_rc)
    mean_m3_far_rc = float(np.mean(s2_m3_far_rc))
    mean_base_far_rc = float(np.mean(s2_base_far_rc))
    mean_abl_far_rc = float(np.mean(s2_abl_far_rc))
    rel_reduction = (
        (mean_base_far_rc - mean_m3_far_rc) / mean_base_far_rc if mean_base_far_rc > 0 else 0.0
    )

    s3_m3 = _strict(s3_all, m3_id)
    s3_base = _strict(s3_all, strongest_id)
    m3_recall = pooled_ratio_ci(
        [r["detected"] or 0.0 for r in s3_m3], [r["events"] or 0.0 for r in s3_m3]
    )
    base_recall = pooled_ratio_ci(
        [r["detected"] or 0.0 for r in s3_base], [r["events"] or 0.0 for r in s3_base]
    )
    m3_delays = [r["delay"] for r in s3_m3 if r["delay"] is not None]
    base_delays = [r["delay"] for r in s3_base if r["delay"] is not None]
    m3_med_delay = float(np.median(m3_delays)) if m3_delays else float("inf")
    base_med_delay = float(np.median(base_delays)) if base_delays else float("inf")

    rq1_supported = (
        rel_reduction >= 0.30
        and far_rc_diff.ci_low > 0.0
        and m3_med_delay <= 1.10 * base_med_delay
        and m3_recall.mean >= base_recall.mean - 0.02
    )

    # RQ1b: withholding context loses at least half of M3's FAR-RC improvement.
    improvement = mean_base_far_rc - mean_m3_far_rc
    abl_loss = mean_abl_far_rc - mean_m3_far_rc
    rq1b_supported = improvement > 0.0 and abl_loss >= 0.5 * improvement

    # RQ3: M3 beats M1, M2, M2r, VARX on Localisation F1 (paired 95% CI lower bound > 0).
    rq3_comparisons: dict[str, dict[str, float | bool]] = {}
    m3_f1_vec = [float(r["f1"] or 0.0) for r in s3_m3]
    for comp in ("m1", "m2", "m2r", "varx"):
        comp_f1_vec = [float(r["f1"] or 0.0) for r in _strict(s3_all, ids[comp])]
        diff = paired_difference_ci(m3_f1_vec, comp_f1_vec)
        rq3_comparisons[comp] = {
            "diff_mean": diff.mean,
            "ci_low": diff.ci_low,
            "ci_high": diff.ci_high,
            "beats": diff.ci_low > 0.0,
        }
    rq3_supported = all(bool(v["beats"]) for v in rq3_comparisons.values())
    gate4_pass = rq1_supported and rq1b_supported and rq3_supported

    m0_s2_far_rc = float(np.mean([float(r["far_rc"] or 0.0) for r in _strict(s2_runs, ids["m0"])]))

    verdict: dict[str, object] = {
        "protocol_version": settings.protocol_version + "+A6",
        "protocol_sha256": file_sha256(REPO / "docs/experiments/evaluation_protocol.md"),
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "strongest_static_baseline": strongest_name,
        "thresholds": thresholds,
        "context_leakage": {"s3a_auroc": s3a_ctx_auc, "s3b_auroc": s3b_ctx_auc},
        "s03_m0_s2_far_rc": m0_s2_far_rc,
        "rq1": {
            "supported": rq1_supported,
            "m3_s2_far_rc": mean_m3_far_rc,
            "baseline_s2_far_rc": mean_base_far_rc,
            "relative_reduction": rel_reduction,
            "paired_diff_ci": [far_rc_diff.ci_low, far_rc_diff.ci_high],
            "m3_s3_recall": m3_recall.mean,
            "baseline_s3_recall": base_recall.mean,
            "m3_s3_median_delay": m3_med_delay,
            "baseline_s3_median_delay": base_med_delay,
        },
        "rq1b": {
            "supported": rq1b_supported,
            "ablation_s2_far_rc": mean_abl_far_rc,
            "improvement_lost_fraction": abl_loss / improvement if improvement > 0 else 0.0,
        },
        "rq3": {"supported": rq3_supported, "comparisons": rq3_comparisons},
        "gate4_verdict": "CONTINUE" if gate4_pass else "STOP_OR_REFRAME",
    }

    manifest = RunManifest(
        protocol_version=settings.protocol_version + "+A6",
        code_revision=code_revision(),
        lock_hash=file_sha256(REPO / "uv.lock"),
        settings=settings,
        runs=tuple(s2_runs + s2_ramp_runs + s3a_runs + s3b_runs),
    )

    out_dir = out if out is not None else HERE / "results"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "manifest.json").write_text(manifest.model_dump_json(indent=1), encoding="utf-8")
    (out_dir / "verdict.json").write_text(json.dumps(verdict, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Results: Experiment E2 (RQ1, RQ1b, RQ3 and Gate 4)",
        "",
        f"Protocol: v1.0 + A6 (`{verdict['protocol_sha256']}`). Code revision: `{manifest.code_revision}`.",
        f"Python: `{verdict['python_version']}` on `{verdict['platform']}`. `uv.lock`: `{manifest.lock_hash}`.",
        f"Seeds: fit `{min(fit_seeds)}..{max(fit_seeds)}`, calibration `{min(cal_seeds)}..{max(cal_seeds)}`, evaluation `{min(eval_seeds)}..{max(eval_seeds)}`.",
        f"Strongest static baseline (A2/A3): **{strongest_name}** (`{strongest_id}`).",
        "",
        "## Pre-registered Gate 4 Verdict",
        "",
        "| Hypothesis / Check | Result | Verdict |",
        "|---|---|---|",
        f"| ADR-0013 Context leakage (S3a / S3b AUROC < 0.55) | {s3a_ctx_auc:.3f} / {s3b_ctx_auc:.3f} | {'PASS' if max(s3a_ctx_auc, s3b_ctx_auc) < 0.55 else 'FAIL'} |",
        f"| S-03 M0 single-channel FAR-RC on S2 (informative) | {m0_s2_far_rc:.3f} | informative |",
        f"| RQ1 / H1 (FAR-RC >= 30% lower, CI>0, delay<=+10%, recall>=-0.02) | FAR-RC {mean_m3_far_rc:.3f} vs {mean_base_far_rc:.3f} ({rel_reduction:.1%} reduction; CI [{far_rc_diff.ci_low:.3f}, {far_rc_diff.ci_high:.3f}]); delay {m3_med_delay:.0f} vs {base_med_delay:.0f}; recall {m3_recall.mean:.3f} vs {base_recall.mean:.3f} | {'SUPPORTED' if rq1_supported else 'REJECTED'} |",
        f"| RQ1b (No-context ablation loses >= 50% FAR-RC gain) | ablation FAR-RC {mean_abl_far_rc:.3f} (lost {verdict['rq1b']['improvement_lost_fraction']:.1%}) | {'SUPPORTED' if rq1b_supported else 'REJECTED'} |",  # type: ignore[index]
        "| RQ3 (M3 beats M1, M2, M2r, VARX on Localisation F1, CI>0) | "
        + ", ".join(
            f"vs {k}: +{v['diff_mean']:.3f} [{v['ci_low']:.3f}, {v['ci_high']:.3f}]"
            for k, v in rq3_comparisons.items()
        )
        + f" | {'SUPPORTED' if rq3_supported else 'REJECTED'} |",
        f"| **Gate 4** | **ADR-0007 stop rule** | **{verdict['gate4_verdict']}** |",
        "",
        "## Summary by Scenario (Calibrated Operating Point)",
        "",
        "| Scenario | Detector | Calibrated Thresh | Recall | Mean F1 | Mean FAR/1000 | Mean FAR-RC | Median Delay | Mean ARL0 | Mean ARL1 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for label, runs in (
        ("S2", s2_runs),
        ("S2-ramp(50)", s2_ramp_runs),
        ("S3a", s3a_runs),
        ("S3b", s3b_runs),
    ):
        for name, did in ids.items():
            rows = _strict(runs, did)
            tot_ev = sum(r["events"] or 0.0 for r in rows)
            rec = sum(r["detected"] or 0.0 for r in rows) / tot_ev if tot_ev > 0 else None
            f1_mean = float(np.mean([r["f1"] or 0.0 for r in rows])) if tot_ev > 0 else None
            far_mean = float(np.mean([r["far"] or 0.0 for r in rows]))
            far_rc_vals = [r["far_rc"] for r in rows if r["far_rc"] is not None]
            far_rc_mean = float(np.mean(far_rc_vals)) if far_rc_vals else None
            dels = [r["delay"] for r in rows if r["delay"] is not None]
            med_del = float(np.median(dels)) if dels else None
            a0s = [r["arl0"] for r in rows if r["arl0"] is not None]
            a1s = [r["arl1"] for r in rows if r["arl1"] is not None]
            lines.append(
                f"| {label} | {name} | {thresholds[did]:.3f} | {_fmt(rec)} | {_fmt(f1_mean)} | "
                f"{far_mean:.2f} | {_fmt(far_rc_mean)} | {_fmt(med_del, 0)} | "
                f"{_fmt(float(np.mean(a0s)) if a0s else None, 0)} | "
                f"{_fmt(float(np.mean(a1s)) if a1s else None, 0)} |"
            )

    lines += [
        "",
        "## What these numbers do and do not show",
        "",
        "- **Simulated evidence only:** results confirm an established multimode-monitoring principle (ADR-0007 amendment) inside TSI's synthetic AR(1) Gaussian simulator. They are not real-world evidence and make no novelty claim.",
        "- **Historical clean references:** M3 and VARX used clean mode references fitted on disjoint seeds `201..205`, separate from calibration (`101..110`) and evaluation (`1..30`). Performance on previously unseen modes without historical clean data is not tested here.",
        "- **Contemporaneous coupling only:** S2/S3 couple channels instantaneously (lag 0), so lag-coefficient detectors (M2) remain blind by construction (ADR-0012).",
    ]
    report = "\n".join(lines) + "\n"
    (out_dir / "results.md").write_text(report, encoding="utf-8")
    print(report)
    return verdict


if __name__ == "__main__":
    main()
