"""Architecture tests against the real source tree."""

from __future__ import annotations

from pathlib import Path

from tests.architecture.analysis import (
    ADAPTER_MODULES,
    MODULE_DEPENDENCIES,
    find_cycles,
    find_experiment_violations,
    find_violations,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = REPO_ROOT / "src"
EXPERIMENTS_ROOT = REPO_ROOT / "experiments"


def test_source_tree_respects_all_dependency_rules() -> None:
    violations = find_violations(SRC_ROOT)
    assert not violations, "\n" + "\n".join(str(v) for v in violations)


def test_experiments_respect_their_boundary() -> None:
    violations = find_experiment_violations(EXPERIMENTS_ROOT)
    assert not violations, "\n" + "\n".join(str(v) for v in violations)


def test_module_dependency_graph_is_acyclic() -> None:
    assert find_cycles(MODULE_DEPENDENCIES) == []


def test_module_dependencies_only_reference_registered_modules() -> None:
    known = set(MODULE_DEPENDENCIES)
    for module, dependencies in MODULE_DEPENDENCIES.items():
        assert dependencies <= known, f"{module} depends on unregistered modules"
        assert module not in dependencies, f"{module} depends on itself"


def test_only_evaluation_and_profiles_may_depend_on_simulation() -> None:
    """Ground truth must never reach the detection side (ADR-0002, ADR-0011).

    ``profiles`` only builds scenario specifications; the ground-truth contract itself stays
    private to ``evaluation`` (rule ``ground-truth-isolation``).
    """
    dependants = {m for m, deps in MODULE_DEPENDENCIES.items() if "simulation" in deps}
    assert dependants <= {"evaluation", "profiles"}


def test_detection_depends_on_no_other_module() -> None:
    assert MODULE_DEPENDENCIES["detection"] == frozenset()


def test_nothing_depends_on_adapter_modules() -> None:
    """Domain-specific profiles stay outside the core (ADR-0007, ADR-0011)."""
    dependants = {m for m, deps in MODULE_DEPENDENCIES.items() if deps & ADAPTER_MODULES}
    assert dependants == set()
