"""Smoke tests for experiments E2 and E3/E4/E5 (run on 1 non-registered seed each)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _load(name: str, rel_path: str) -> object:
    spec = importlib.util.spec_from_file_location(name, REPO / rel_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_e2_script_runs_end_to_end_and_writes_verdict(tmp_path: Path) -> None:
    module = _load("e2_run", "experiments/e2/run.py")
    verdict = module.main(  # type: ignore[attr-defined]
        eval_seeds=(701,), cal_seeds=(901,), fit_seeds=(951,), out=tmp_path
    )
    assert verdict["gate4_verdict"] in {"CONTINUE", "STOP_OR_REFRAME"}
    saved = json.loads((tmp_path / "verdict.json").read_text(encoding="utf-8"))
    assert saved["protocol_version"] == "1.0+A6"
    assert (tmp_path / "manifest.json").is_file()
    assert (tmp_path / "results.md").is_file()


def test_e3_e4_e5_script_runs_end_to_end_and_writes_summary(tmp_path: Path) -> None:
    module = _load("e345_run", "experiments/e3_e4_e5/run.py")
    summary = module.main(  # type: ignore[attr-defined]
        eval_seeds=(701,), cal_seeds=(901,), fit_seeds=(951,), out=tmp_path
    )
    assert "e3_missingness" in summary
    assert "e4_online_calibration" in summary
    assert "e5_cross_domain" in summary
    assert (tmp_path / "manifest.json").is_file()
    assert (tmp_path / "summary.json").is_file()
    assert (tmp_path / "results.md").is_file()
