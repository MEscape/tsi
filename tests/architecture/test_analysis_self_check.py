"""Prove the architecture rules actually detect violations, using synthetic source trees."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.architecture.analysis import find_cycles, find_experiment_violations, find_violations

M = "tsi/modules"
GT = "tsi.modules.simulation.contracts.ground_truth"

VIOLATIONS = [
    # domain purity
    (f"{M}/detection/domain/model.py", "import sqlalchemy", "domain-purity"),
    (f"{M}/detection/domain/model.py", "from pydantic import BaseModel", "domain-purity"),
    (f"{M}/detection/domain/model.py", "import fastapi", "domain-purity"),
    # layer direction inside one module
    (
        f"{M}/detection/domain/model.py",
        "from tsi.modules.detection.application import pipeline",
        "layer-direction",
    ),
    (f"{M}/detection/domain/model.py", "from ..infrastructure import repo", "layer-direction"),
    (
        f"{M}/evaluation/domain/model.py",
        "from tsi.modules.simulation.contracts import ScenarioSpec",
        "layer-direction",
    ),
    (
        f"{M}/detection/application/pipeline.py",
        "from tsi.modules.detection.infrastructure import repo",
        "layer-direction",
    ),
    (
        f"{M}/detection/api/router.py",
        "from tsi.modules.detection.infrastructure import repo",
        "layer-direction",
    ),
    # database and web libraries
    (
        f"{M}/detection/application/pipeline.py",
        "import sqlalchemy",
        "db-library-outside-infrastructure",
    ),
    (f"{M}/detection/application/pipeline.py", "import fastapi", "web-library-outside-api"),
    (f"{M}/detection/api/router.py", "import sqlalchemy", "db-library-outside-infrastructure"),
    # other modules only through contracts
    (
        f"{M}/evaluation/application/runner.py",
        "from tsi.modules.simulation.domain import generator",
        "cross-module-contracts-only",
    ),
    (
        f"{M}/evaluation/application/runner.py",
        "from tsi.modules.simulation import something",
        "cross-module-contracts-only",
    ),
    (
        f"{M}/detection/application/pipeline.py",
        "from tsi.modules.profiles.city import settings",
        "cross-module-contracts-only",
    ),
    # explicit dependency graph
    (
        f"{M}/simulation/application/run.py",
        "from tsi.modules.detection.contracts import Alarm",
        "module-dependency-matrix",
    ),
    (
        f"{M}/detection/application/pipeline.py",
        "from tsi.modules.simulation.contracts import ScenarioSpec",
        "module-dependency-matrix",
    ),
    (
        f"{M}/evaluation/application/runner.py",
        "from tsi.modules.profiles.contracts import ProfileSpec",
        "module-dependency-matrix",
    ),
    # ground-truth isolation (ADR-0002, ADR-0011)
    (
        f"{M}/detection/application/pipeline.py",
        f"from {GT} import GroundTruth",
        "ground-truth-isolation",
    ),
    (
        f"{M}/profiles/city/setup.py",
        "from tsi.modules.simulation.contracts import ground_truth",
        "ground-truth-isolation",
    ),
    (f"{M}/profiles/city/setup.py", f"import {GT}", "ground-truth-isolation"),
    (
        f"{M}/simulation/contracts/__init__.py",
        "from . import ground_truth",
        "ground-truth-isolation",
    ),
    ("tsi/bootstrap/wiring.py", f"from {GT} import GroundTruth", "ground-truth-isolation"),
    # experimental code isolation (ADR-0009)
    (
        f"{M}/detection/application/pipeline.py",
        "from tsi.modules.detection.candidates import m3",
        "experimental-code-isolation",
    ),
    (
        f"{M}/detection/baselines/m2.py",
        "from tsi.modules.detection.candidates import m3",
        "experimental-code-isolation",
    ),
    (
        f"{M}/evaluation/application/runner.py",
        "from tsi.modules.detection.candidates import m3",
        "experimental-code-isolation",
    ),
    # shared kernel and composition roots
    ("tsi/shared/domain/ids.py", "from tsi.modules.simulation import contracts", "layer-direction"),
    (
        "tsi/shared/domain/ids.py",
        "from tsi.shared.infrastructure import structured_logging",
        "layer-direction",
    ),
    ("tsi/shared/application/ports.py", "import sqlalchemy", "db-library-outside-infrastructure"),
    ("tsi/shared/infrastructure/db.py", "from tsi.bootstrap import settings", "layer-direction"),
    (
        f"{M}/detection/application/pipeline.py",
        "from tsi.bootstrap import settings",
        "layer-direction",
    ),
]


@pytest.mark.parametrize(("relative_path", "code", "expected_rule"), VIOLATIONS)
def test_detects_violation(
    tmp_path: Path, relative_path: str, code: str, expected_rule: str
) -> None:
    file = tmp_path / relative_path
    file.parent.mkdir(parents=True)
    file.write_text(code + "\n", encoding="utf-8")

    found = {v.rule for v in find_violations(tmp_path)}

    assert found == {expected_rule}


def test_detects_unregistered_module(tmp_path: Path) -> None:
    (tmp_path / M / "rogue").mkdir(parents=True)
    (tmp_path / M / "rogue" / "__init__.py").write_text("", encoding="utf-8")

    assert {v.rule for v in find_violations(tmp_path)} == {"unregistered-module"}


def test_accepts_a_compliant_tree(tmp_path: Path) -> None:
    files = {
        f"{M}/detection/domain/model.py": "from __future__ import annotations\n"
        "from dataclasses import dataclass\n"
        "import numpy\n"
        "from tsi.shared.domain import model\n",
        f"{M}/detection/contracts/events.py": "from pydantic import BaseModel\n"
        "from tsi.shared.application import envelope\n",
        f"{M}/detection/application/pipeline.py": "from . import commands\n"
        "from tsi.modules.detection.domain import model\n"
        "from tsi.modules.detection.contracts import events\n"
        "from tsi.shared.application import ports\n",
        f"{M}/detection/baselines/m0.py": "from tsi.modules.detection.domain import model\n",
        f"{M}/detection/candidates/m3.py": "from tsi.modules.detection.baselines import m0\n",
        f"{M}/detection/infrastructure/repo.py": "import sqlalchemy\n"
        "from tsi.modules.detection.domain import model\n"
        "from tsi.shared.infrastructure import db\n",
        f"{M}/evaluation/application/runner.py": (
            f"from {GT} import GroundTruth\n"
            "from tsi.modules.simulation.contracts import ScenarioSpec\n"
            "from tsi.modules.detection.contracts import Alarm\n"
        ),
        f"{M}/simulation/application/run.py": f"from {GT} import GroundTruth\n",
        f"{M}/simulation/contracts/ground_truth.py": "from tsi.shared.domain import model\n",
        f"{M}/profiles/city/setup.py": "from tsi.modules.simulation.contracts import ScenarioSpec\n"
        "from tsi.modules.detection.contracts import DetectorConfig\n"
        "from tsi.shared.domain import model\n",
        "tsi/shared/infrastructure/db.py": (
            "import sqlalchemy\nfrom tsi.shared.application import ports\n"
        ),
        "tsi/bootstrap/wiring.py": "from tsi.modules.detection.candidates import m3\n"
        "from tsi.modules.profiles.city import setup\n",
        "tsi/api/app.py": "import fastapi\nfrom tsi.bootstrap import wiring\n",
    }
    for relative_path, code in files.items():
        file = tmp_path / relative_path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(code, encoding="utf-8")

    assert find_violations(tmp_path) == []


def test_find_cycles_reports_a_cycle() -> None:
    graph = {"a": frozenset({"b"}), "b": frozenset({"c"}), "c": frozenset({"a"})}

    assert find_cycles(graph) != []


def test_find_cycles_accepts_a_dag() -> None:
    graph = {"a": frozenset({"b", "c"}), "b": frozenset({"c"}), "c": frozenset()}

    assert find_cycles(graph) == []


EXPERIMENT_VIOLATIONS = [
    (
        "experiments/run.py",
        "from tsi.modules.simulation.domain import generator",
        "experiment-boundary",
    ),
    (
        "experiments/run.py",
        "from tsi.modules.detection.application import pipeline",
        "experiment-boundary",
    ),
    (
        "experiments/run.py",
        "from tsi.modules.evaluation.domain import metrics",
        "experiment-boundary",
    ),
    (
        "experiments/run.py",
        "from tsi.modules.evaluation.infrastructure import store",
        "experiment-boundary",
    ),
    ("experiments/run.py", f"from {GT} import GroundTruth", "ground-truth-isolation"),
    (
        "experiments/run.py",
        "from tsi.modules.simulation.contracts import ground_truth",
        "ground-truth-isolation",
    ),
]


@pytest.mark.parametrize(("relative_path", "code", "expected_rule"), EXPERIMENT_VIOLATIONS)
def test_detects_experiment_violation(
    tmp_path: Path, relative_path: str, code: str, expected_rule: str
) -> None:
    file = tmp_path / relative_path
    file.parent.mkdir(parents=True)
    file.write_text(code + "\n", encoding="utf-8")

    found = {v.rule for v in find_experiment_violations(tmp_path / "experiments")}

    assert found == {expected_rule}


def test_accepts_a_compliant_experiment(tmp_path: Path) -> None:
    code = (
        "import numpy\n"
        "from tsi.shared.domain import model\n"
        "from tsi.bootstrap import settings\n"
        "from tsi.modules.simulation.contracts import ScenarioSpec\n"
        "from tsi.modules.detection.contracts import Alarm\n"
        "from tsi.modules.detection.baselines import m0\n"
        "from tsi.modules.detection.candidates import m3\n"
        "from tsi.modules.evaluation.contracts import ExperimentSpec\n"
        "from tsi.modules.evaluation.application import runner\n"
        "from tsi.modules.profiles.city import setup\n"
    )
    file = tmp_path / "experiments" / "h1" / "run.py"
    file.parent.mkdir(parents=True)
    file.write_text(code, encoding="utf-8")

    assert find_experiment_violations(tmp_path / "experiments") == []


def test_a_missing_experiments_directory_has_no_violations(tmp_path: Path) -> None:
    assert find_experiment_violations(tmp_path / "experiments") == []
