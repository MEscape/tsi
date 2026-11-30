"""Smoke test: the experiment script runs end to end on two seeds and writes its outputs.

The script lives outside the package and is not type-checked, so without this test it could break
unnoticed when interfaces change (it did once, during the role-aware detector refactor).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def test_the_e0_e1_script_runs_on_two_seeds(tmp_path: Path) -> None:
    spec = importlib.util.spec_from_file_location("e0_e1_run", REPO / "experiments/e0_e1/run.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    module.main(seeds=range(1, 3), out=tmp_path)

    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["runs"]) == 4  # two seeds, scenarios S1 and S0
    assert manifest["protocol_version"] == "1.0+A6"
    assert len(manifest["lock_hash"]) == 64
    report = (tmp_path / "results.md").read_text(encoding="utf-8")
    assert "E0b" in report
    assert "m2r-var-residual" in report
