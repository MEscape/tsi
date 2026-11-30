"""E0, E0b, E1 and the S1 baseline characterisation (evaluation protocol v1.0 with amendment A1).

Run from the repository root:  uv run python experiments/e0_e1/run.py
Writes experiments/e0_e1/results/manifest.json and results.md.
"""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import numpy as np

from tsi.bootstrap.wiring import (
    baseline_factories,
    make_runner,
    make_simulator,
    s0_value_anomalies,
    s1_relation_change,
)
from tsi.modules.evaluation.application.leakage import identifier_invariance, metadata_is_label_free
from tsi.modules.evaluation.contracts import ExperimentSettings, RunManifest, RunResult

SEEDS = range(1, 31)
E0B_MAX_RECALL = 0.10  # protocol section 5
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def code_revision() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=REPO, check=True
        )
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unversioned (no git repository)"


def lock_hash() -> str:
    return hashlib.sha256((REPO / "uv.lock").read_bytes()).hexdigest()


def pooled(runs: list[RunResult], detector_id: str, mode: str) -> dict[str, float | None]:
    points = [
        getattr(next(d for d in r.results if d.detector_id == detector_id), mode) for r in runs
    ]
    detected = np.array([p.n_detected for p in points])
    events = np.array([p.n_events for p in points])
    f1s = np.array([p.f1 if p.f1 is not None else 0.0 for p in points], dtype=np.float64)
    rng = np.random.default_rng(0)
    draws = rng.integers(0, len(points), size=(10_000, len(points)))
    boot = detected[draws].sum(axis=1) / events[draws].sum(axis=1)
    delays = [p.median_delay_steps for p in points if p.median_delay_steps is not None]
    return {
        "detected": float(detected.sum()),
        "events": float(events.sum()),
        "recall": float(detected.sum() / events.sum()),
        "ci_low": float(np.quantile(boot, 0.025)),
        "ci_high": float(np.quantile(boot, 0.975)),
        "mean_f1": float(np.mean(f1s)),
        "mean_far": float(np.mean([p.far_per_1000 for p in points])),
        "max_far": float(np.max([p.far_per_1000 for p in points])),
        "median_delay": float(np.median(delays)) if delays else None,
    }


def fmt(value: float | None, digits: int = 2) -> str:
    return "-" if value is None else f"{value:.{digits}f}"


def main(seeds: range = SEEDS, out: Path | None = None) -> None:
    settings = ExperimentSettings()
    factories = baseline_factories()
    runner = make_runner()
    simulator = make_simulator()
    ids = {name: factory(()).detector_id for name, factory in factories.items()}

    s1_runs = [runner.run(s1_relation_change(s), list(factories.values()), settings) for s in seeds]
    s0_runs = [runner.run(s0_value_anomalies(s), list(factories.values()), settings) for s in seeds]

    leakage = {
        name: [
            problem
            for s in seeds
            for problem in identifier_invariance(
                factory, simulator.generate(s1_relation_change(s)), s
            )
        ]
        for name, factory in factories.items()
    }
    metadata_ok = all(
        metadata_is_label_free(simulator.generate(make(s)))
        for s in seeds
        for make in (s0_value_anomalies, s1_relation_change)
    )

    manifest = RunManifest(
        protocol_version=settings.protocol_version + "+A6",
        code_revision=code_revision(),
        lock_hash=lock_hash(),
        settings=settings,
        runs=tuple(s1_runs + s0_runs),
    )
    out = out if out is not None else HERE / "results"
    out.mkdir(exist_ok=True)
    (out / "manifest.json").write_text(manifest.model_dump_json(indent=1), encoding="utf-8")

    m0_lenient = pooled(s1_runs, ids["m0"], "lenient")
    m0_strict_s0 = pooled(s0_runs, ids["m0"], "strict")
    e0_pass = metadata_ok and all(not problems for problems in leakage.values())
    e0b_pass = (m0_lenient["recall"] or 0.0) <= E0B_MAX_RECALL

    lines = [
        "# Results: E0, E0b, E1 and S1 baseline characterisation",
        "",
        f"Protocol: v1.0 with amendment A6 (exact threshold sweep, event-level precision). Seeds 1 to 30. Code revision: {manifest.code_revision}.",
        f"`uv.lock` SHA-256: {manifest.lock_hash}.",
        f"Settings: tolerance {settings.tolerance_steps} steps, merge gap {settings.merge_gap_steps}, "
        f"matched false-alarm rate {settings.target_far_per_1000} per 1000 steps.",
        "",
        "## Checks",
        "",
        "| Check | Criterion | Result | Verdict |",
        "|---|---|---|---|",
        "| E0 identifier and column-order invariance | no differences for any baseline on 30 seeds | "
        + ", ".join(f"{n}: {len(p)} differences" for n, p in leakage.items())
        + f" | {'PASS' if all(not p for p in leakage.values()) else 'FAIL'} |",
        f"| E0 metadata label-free (structural) | timestamps regular, no missing cells | {metadata_ok} | "
        f"{'PASS' if metadata_ok else 'FAIL'} |",
        "| E0 determinism | same seed, identical data | covered by golden-hash unit tests | "
        "see test suite |",
        f"| E0b S1 is not solvable by marginals | M0 pooled lenient recall <= {E0B_MAX_RECALL} | "
        f"{m0_lenient['recall']:.3f} ({m0_lenient['detected']:.0f}/{m0_lenient['events']:.0f}; 95% CI "
        f"{m0_lenient['ci_low']:.3f} to {m0_lenient['ci_high']:.3f}) | "
        f"{'PASS' if e0b_pass else 'FAIL'} |",
        f"| E1 M0 on S0 value anomalies (sanity) | informative only | strict recall "
        f"{m0_strict_s0['recall']:.3f} ({m0_strict_s0['detected']:.0f}/{m0_strict_s0['events']:.0f}), "
        f"mean false-alarm rate {m0_strict_s0['mean_far']:.2f} | n/a |",
        "",
        "## S1: pooled over 30 seeds, at the matched false-alarm rate",
        "",
        "Recall is pooled over 60 true relation changes (2 per run); the interval is a 95% bootstrap "
        "over seeds. Delay is the median over runs of the per-run median, in steps.",
        "",
        "| Detector | Strict recall | 95% CI | Lenient recall | Mean F1 | Mean FAR /1000 | Max FAR /1000 | Median delay |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, detector_id in ids.items():
        strict = pooled(s1_runs, detector_id, "strict")
        lenient = pooled(s1_runs, detector_id, "lenient")
        lines.append(
            f"| {name} ({detector_id}) | {strict['recall']:.3f} | {strict['ci_low']:.3f} to "
            f"{strict['ci_high']:.3f} | {lenient['recall']:.3f} | {strict['mean_f1']:.3f} | "
            f"{strict['mean_far']:.2f} | {strict['max_far']:.2f} | {fmt(strict['median_delay'], 0)} |"
        )
    lines += [
        "",
        "## What these numbers do and do not show",
        "",
        "- They characterise four baselines on one simulated scenario family. They are **not** a test "
        "of the candidate method (M3 and scenario S2 do not exist), so RQ1 to RQ3 are untested.",
        "- Operating thresholds were chosen per run with knowledge of the ground truth (protocol A1); "
        "real deployments cannot do that.",
        "- S1 couples channels contemporaneously. Detectors built on lagged coefficients (M2) cannot "
        "see such a change by construction (ADR-0012); a low M2 score is a statement about the "
        "simulator as much as about the method.",
        "- Seeds 1 to 10 were used for exploration before the amendment (disclosed in the protocol).",
    ]
    (out / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nE0 {'PASS' if e0_pass else 'FAIL'}; E0b {'PASS' if e0b_pass else 'FAIL'}")


if __name__ == "__main__":
    main()
