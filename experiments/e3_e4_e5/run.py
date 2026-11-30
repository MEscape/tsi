"""Experiments E3 (missingness S6), E4 (online calibration on S4), and E5 (cross-domain profiles).

Implements protocol section 5 for E3, E4, and RQ2/E5 (backlog V-06, U-06).
Run from the repository root:  uv run python experiments/e3_e4_e5/run.py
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
    OnlineCalibratedDetector,
    OnlineCalibrationConfig,
    baseline_factories,
    make_runner,
    make_simulator,
    s4_gradual_drift,
    s6_missingness,
)
from tsi.modules.detection.candidates import (
    ModeConditionedRelationDetector,
    ModeRelationConfig,
    fit_mode_references,
)
from tsi.modules.detection.contracts import Detector
from tsi.modules.evaluation.application.stats import calibration_error
from tsi.modules.evaluation.contracts import ExperimentSettings, RunManifest
from tsi.modules.profiles import (
    AUTOMOTIVE_PROFILE,
    GENERIC_PROFILE,
    IT_INFRA_PROFILE,
    SMART_CITY_PROFILE,
)
from tsi.shared.domain.model import Channel

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DetectorFactory = Callable[[Sequence[Channel]], Detector]


def _code_revision() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=REPO, check=True
        )
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unversioned (no git repository)"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_e3(seeds: Sequence[int]) -> dict[str, object]:
    """E3: Localisation F1 at 25% missingness >= 70% of F1 at 0% missingness (S6)."""
    runner = make_runner()
    settings = ExperimentSettings()
    m2r = baseline_factories()["m2r"]
    by_rate: dict[str, dict[str, float]] = {}
    for rate in (0.0, 0.10, 0.25, 0.40):
        f1s: list[float] = []
        recalls: list[float] = []
        aucs: list[float] = []
        for s in seeds:
            spec = s6_missingness(s, missing_rate=rate, burst_length=1)
            res = runner.run(spec, [m2r], settings).results[0].strict
            f1s.append(res.f1 if res.f1 is not None else 0.0)
            recalls.append(res.recall if res.recall is not None else 0.0)
            aucs.append(runner.metadata_leakage_auroc(spec))
        by_rate[f"{round(rate * 100)}%"] = {
            "mean_f1": float(np.mean(f1s)),
            "mean_recall": float(np.mean(recalls)),
            "max_metadata_auroc": float(np.max(aucs)),
        }
    f1_0 = by_rate["0%"]["mean_f1"]
    f1_25 = by_rate["25%"]["mean_f1"]
    ratio = f1_25 / f1_0 if f1_0 > 0.0 else 0.0
    return {
        "by_rate": by_rate,
        "f1_ratio_25_to_0": ratio,
        "supported": ratio >= 0.70,
    }


def run_e4(seeds: Sequence[int]) -> dict[str, object]:
    """E4: Online ACI calibration error <= 25% relative on fault-free stretches of S4."""
    sim = make_simulator()
    m2r = baseline_factories()["m2r"]
    cfg = OnlineCalibrationConfig(
        target_rate=0.02, gamma=0.015, history_size=200, warmup_steps=50, eval_stride=5
    )
    emp_rates: list[float] = []
    for s in seeds:
        spec = s4_gradual_drift(s, ramp_steps=300)
        run = sim.generate(spec)
        det = OnlineCalibratedDetector(m2r(run.channels), cfg)
        alarms = det.update(run.observations)
        # Fault-free stretch: steps [500 + warmup*stride, 1400) before any S4 drift starts (>= 1500).
        start_clean = 500 + cfg.warmup_steps * cfg.eval_stride
        end_clean = 1400
        n_eval_steps = (end_clean - start_clean) // cfg.eval_stride
        fired_steps = {a.step for a in alarms if start_clean <= a.step < end_clean}
        emp_rates.append(len(fired_steps) / max(n_eval_steps, 1))
    mean_rate = float(np.mean(emp_rates))
    rel_err = calibration_error(mean_rate, cfg.target_rate)
    return {
        "target_step_rate": cfg.target_rate,
        "empirical_clean_rate": mean_rate,
        "relative_calibration_error": rel_err,
        "supported": rel_err <= 0.25,
    }


def run_e5(
    eval_seeds: Sequence[int], cal_seeds: Sequence[int], fit_seeds: Sequence[int]
) -> dict[str, object]:
    """RQ2 / E5: Same unmodified core across generic, smart-city, automotive, and IT profiles."""
    sim = make_simulator()
    runner = make_runner()
    settings = ExperimentSettings()
    per_domain: dict[str, dict[str, float]] = {}

    for profile in (GENERIC_PROFILE, SMART_CITY_PROFILE, AUTOMOTIVE_PROFILE, IT_INFRA_PROFILE):
        assert profile.build_c0
        assert profile.build_c1
        assert profile.build_s3a
        assert profile.build_s2
        fit_runs = [
            sim.generate(spec)
            for s in fit_seeds
            for spec in (profile.build_c0(s), profile.build_c1(s))
        ]
        ref = fit_mode_references([r.observations for r in fit_runs], fit_runs[0].channels)
        m3_factory: DetectorFactory = lambda ch, r=ref: ModeConditionedRelationDetector(  # type: ignore[misc]  # noqa: E731
            ModeRelationConfig(), channels=ch, reference=r
        )
        cal_specs = [spec for s in cal_seeds for spec in (profile.build_c0(s), profile.build_c1(s))]
        th = runner.calibrate(cal_specs, [m3_factory], settings)
        s3a_runs = [
            runner.run_calibrated(profile.build_s3a(s), [m3_factory], th, settings)
            for s in eval_seeds
        ]
        s2_runs = [
            runner.run_calibrated(profile.build_s2(s), [m3_factory], th, settings)
            for s in eval_seeds
        ]
        f1s = [r.results[0].strict.f1 or 0.0 for r in s3a_runs]
        recs = [r.results[0].strict.recall or 0.0 for r in s3a_runs]
        far_rcs = [r.results[0].strict.far_rc or 0.0 for r in s2_runs]
        per_domain[profile.name] = {
            "mean_f1": float(np.mean(f1s)),
            "mean_recall": float(np.mean(recs)),
            "mean_s2_far_rc": float(np.mean(far_rcs)),
        }

    base_f1 = per_domain["generic"]["mean_f1"]
    transfers = {
        name: (vals["mean_f1"] / base_f1 if base_f1 > 0.0 else 0.0)
        for name, vals in per_domain.items()
        if name != "generic"
    }
    return {
        "per_domain": per_domain,
        "transfer_ratio_vs_generic": transfers,
        "supported": all(r >= 0.80 for r in transfers.values()),
    }


def main(
    eval_seeds: Sequence[int] = range(1, 11),
    cal_seeds: Sequence[int] = range(101, 106),
    fit_seeds: Sequence[int] = range(201, 204),
    out: Path | None = None,
) -> dict[str, object]:
    e3 = run_e3(eval_seeds)
    e4 = run_e4(eval_seeds)
    e5 = run_e5(eval_seeds, cal_seeds, fit_seeds)

    summary: dict[str, object] = {
        "protocol_version": "1.0+A6",
        "protocol_hash": _sha256(REPO / "docs/experiments/evaluation_protocol.md"),
        "code_revision": _code_revision(),
        "lock_hash": _sha256(REPO / "uv.lock"),
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "e3_missingness": e3,
        "e4_online_calibration": e4,
        "e5_cross_domain": e5,
    }

    manifest = RunManifest(
        protocol_version="1.0+A6",
        code_revision=str(summary["code_revision"]),
        lock_hash=str(summary["lock_hash"]),
        protocol_hash=str(summary["protocol_hash"]),
        python_version=str(summary["python_version"]),
        platform_info=str(summary["platform"]),
        settings=ExperimentSettings(),
        runs=(),
    )
    out_dir = out if out is not None else HERE / "results"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "manifest.json").write_text(manifest.model_dump_json(indent=1), encoding="utf-8")
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    e5_transfers = e5["transfer_ratio_vs_generic"]
    assert isinstance(e5_transfers, dict)
    lines = [
        "# Results: E3 (Missingness), E4 (Online Calibration), and E5 (Cross-Domain Profiles)",
        "",
        f"Protocol: `1.0+A6` (`{summary['protocol_hash']}`). Seeds: eval `{min(eval_seeds)}..{max(eval_seeds)}`, cal `{min(cal_seeds)}..{max(cal_seeds)}`, fit `{min(fit_seeds)}..{max(fit_seeds)}`.",
        "",
        "## Verdicts",
        "",
        "| Experiment | Criterion | Result | Verdict |",
        "|---|---|---|---|",
        f"| E3 (S6 missingness) | F1(25%) / F1(0%) >= 0.70 | ratio = {e3['f1_ratio_25_to_0']:.3f} | {'SUPPORTED' if e3['supported'] else 'REJECTED'} |",
        f"| E4 (S4 online ACI) | Relative calibration error <= 0.25 | err = {e4['relative_calibration_error']:.3f} (emp {e4['empirical_clean_rate']:.4f} vs {e4['target_step_rate']:.4f}) | {'SUPPORTED' if e4['supported'] else 'REJECTED'} |",
        "| E5 (RQ2 profiles) | Each domain F1 >= 0.80 * generic | "
        + ", ".join(f"{k}: {v:.3f}" for k, v in e5_transfers.items())
        + f" | {'SUPPORTED' if e5['supported'] else 'REJECTED'} |",
        "",
        "## Note",
        "Simulated evidence only (ADR-0007). No novelty or real-world transfer claim.",
    ]
    report = "\n".join(lines) + "\n"
    (out_dir / "results.md").write_text(report, encoding="utf-8")
    print(report)
    return summary


if __name__ == "__main__":
    main()
