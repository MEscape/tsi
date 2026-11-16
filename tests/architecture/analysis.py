"""Static import analysis behind the architecture tests.

The rules here are the executable form of ADR-0002, ADR-0009 and ADR-0011
(docs/architecture/module_dependencies.md).
They are deliberately independent of how many modules exist yet: modules that are
not implemented simply contribute no files.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

ROOT_PACKAGE = "tsi"

#: Which modules each module may depend on (always through ``contracts`` only).
#: This mapping is the single source of truth for the module dependency graph.
MODULE_DEPENDENCIES: Mapping[str, frozenset[str]] = {
    "simulation": frozenset(),
    "detection": frozenset(),
    "evaluation": frozenset({"simulation", "detection"}),
    "profiles": frozenset({"simulation", "detection"}),
}

#: Modules that hold configuration and adapters instead of layered business logic. Every package
#: inside them may use other modules' contracts. Only the composition root and ``experiments/``
#: may import them (no entry of MODULE_DEPENDENCIES may list them).
ADAPTER_MODULES = frozenset({"profiles"})

#: Only ``evaluation`` (and the non-contract parts of ``simulation``) may import this module.
GROUND_TRUTH_CONTRACT = "tsi.modules.simulation.contracts.ground_truth"

#: Experimental code: importable only from its own package, the composition root and experiments/.
EXPERIMENTAL_PACKAGES = frozenset({"tsi.modules.detection.candidates"})

DB_LIBRARIES = frozenset({"sqlalchemy", "alembic", "psycopg"})
WEB_LIBRARIES = frozenset({"fastapi", "starlette", "uvicorn"})
DOMAIN_FORBIDDEN_LIBRARIES = (
    DB_LIBRARIES | WEB_LIBRARIES | {"pydantic", "pydantic_settings", "structlog"}
)

# Layers a module layer may import from *within the same module*.
_OWN_LAYER_ALLOWED: Mapping[str, frozenset[str]] = {
    "domain": frozenset({"domain"}),
    "contracts": frozenset({"contracts"}),
    "application": frozenset({"domain", "application", "contracts"}),
    "infrastructure": frozenset({"domain", "application", "contracts", "infrastructure"}),
    "api": frozenset({"application", "contracts", "api"}),
}

# Shared-kernel layers a module layer may import.
_SHARED_FROM_MODULE_ALLOWED: Mapping[str, frozenset[str]] = {
    "domain": frozenset({"domain"}),
    "contracts": frozenset({"domain", "application"}),
    "application": frozenset({"domain", "application"}),
    "infrastructure": frozenset({"domain", "application", "infrastructure"}),
    "api": frozenset({"domain", "application"}),
}

# Shared-kernel layers a shared-kernel layer may import.
_SHARED_FROM_SHARED_ALLOWED: Mapping[str, frozenset[str]] = {
    "domain": frozenset({"domain"}),
    "application": frozenset({"domain", "application"}),
    "infrastructure": frozenset({"domain", "application", "infrastructure"}),
}

# Only these layers of a module may use another module's contracts.
_MAY_USE_OTHER_MODULE_CONTRACTS = frozenset({"application", "infrastructure"})


@dataclass(frozen=True)
class Location:
    """Where a dotted name sits in the TSI package tree."""

    kind: str  # "shared" | "module" | "composition" | "modules-root" | "other"
    name: str | None  # module name for kind == "module"
    layer: str | None


@dataclass(frozen=True)
class Violation:
    rule: str
    source: str
    target: str

    def __str__(self) -> str:
        return f"[{self.rule}] {self.source} imports {self.target}"


def locate(dotted: str) -> Location | None:
    """Classify a dotted name; ``None`` means it is not part of TSI (or the bare root)."""
    parts = dotted.split(".")
    if parts[0] != ROOT_PACKAGE or len(parts) == 1:
        return None
    head = parts[1]
    if head == "shared":
        return Location("shared", None, parts[2] if len(parts) > 2 else None)
    if head == "modules":
        if len(parts) == 2:
            return Location("modules-root", None, None)
        return Location("module", parts[2], parts[3] if len(parts) > 3 else None)
    if head in {"bootstrap", "api"}:
        return Location("composition", head, None)
    return Location("other", head, None)


def module_name(path: Path, src_root: Path) -> tuple[str, bool]:
    parts = list(path.relative_to(src_root).with_suffix("").parts)
    is_package = parts[-1] == "__init__"
    if is_package:
        parts.pop()
    return ".".join(parts), is_package


def _resolve_from(node: ast.ImportFrom, module: str, is_package: bool) -> str | None:
    if node.level == 0:
        return node.module
    package_parts = module.split(".") if is_package else module.split(".")[:-1]
    drop = node.level - 1
    if drop > len(package_parts):
        return None
    base = package_parts[: len(package_parts) - drop]
    if node.module:
        base = [*base, *node.module.split(".")]
    return ".".join(base)


def imported_names(tree: ast.AST, module: str, is_package: bool) -> Iterator[str]:
    """Yield every dotted name a file imports. ``from a import b`` counts as ``a.b``."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name
        elif isinstance(node, ast.ImportFrom):
            base = _resolve_from(node, module, is_package)
            if base is None:
                continue
            for alias in node.names:
                yield base if alias.name == "*" else f"{base}.{alias.name}"


def _check_external(source: Location, root: str) -> str | None:
    if source.kind in {"composition", "other"}:
        return None
    if source.layer == "domain":
        return "domain-purity" if root in DOMAIN_FORBIDDEN_LIBRARIES else None
    if root in DB_LIBRARIES and source.layer != "infrastructure":
        return "db-library-outside-infrastructure"
    if root in WEB_LIBRARIES and source.layer != "api":
        return "web-library-outside-api"
    return None


def _check_shared_source(source: Location, dest: Location) -> str | None:
    if dest.kind != "shared":
        return "layer-direction"
    if source.layer is None or dest.layer is None:
        return None
    allowed = _SHARED_FROM_SHARED_ALLOWED.get(source.layer)
    return None if allowed is None or dest.layer in allowed else "layer-direction"


def _check_module_source(source: Location, dest: Location) -> str | None:
    if dest.kind == "composition":
        return "layer-direction"
    if dest.kind == "shared":
        if source.layer is None or dest.layer is None:
            return None
        allowed = _SHARED_FROM_MODULE_ALLOWED.get(source.layer)
        return None if allowed is None or dest.layer in allowed else "layer-direction"
    if dest.kind != "module":
        return None
    if dest.name == source.name:
        if source.layer is None or dest.layer is None:
            return None
        allowed_own = _OWN_LAYER_ALLOWED.get(source.layer)
        return None if allowed_own is None or dest.layer in allowed_own else "layer-direction"
    # Importing another module.
    if dest.layer != "contracts":
        return "cross-module-contracts-only"
    assert source.name is not None
    if dest.name not in MODULE_DEPENDENCIES.get(source.name, frozenset()):
        return "module-dependency-matrix"
    if source.name not in ADAPTER_MODULES and source.layer not in _MAY_USE_OTHER_MODULE_CONTRACTS:
        return "layer-direction"
    return None


def _is_or_inside(target: str, package: str) -> bool:
    return target == package or target.startswith(package + ".")


def _check_special(source: Location, source_module: str, target: str) -> str | None:
    """Rules that take precedence over the generic ones because they are more specific."""
    if _is_or_inside(target, GROUND_TRUTH_CONTRACT):
        is_evaluation = source.kind == "module" and source.name == "evaluation"
        is_simulation_internal = (
            source.kind == "module"
            and source.name == "simulation"
            # The contracts package itself must not re-export ground truth.
            and source_module != "tsi.modules.simulation.contracts"
        )
        if not (is_evaluation or is_simulation_internal):
            return "ground-truth-isolation"
    for package in EXPERIMENTAL_PACKAGES:
        if _is_or_inside(target, package) and not (
            source.kind == "composition" or _is_or_inside(source_module, package)
        ):
            return "experimental-code-isolation"
    return None


def _check(source: Location, source_module: str, target: str) -> str | None:
    special = _check_special(source, source_module, target)
    if special is not None:
        return special
    dest = locate(target)
    if dest is None:
        root = target.split(".")[0]
        return None if root == ROOT_PACKAGE else _check_external(source, root)
    if source.kind == "shared":
        return _check_shared_source(source, dest)
    if source.kind == "module":
        return _check_module_source(source, dest)
    return None  # composition roots may wire anything


def _unregistered_modules(src_root: Path) -> list[Violation]:
    modules_dir = src_root / ROOT_PACKAGE / "modules"
    if not modules_dir.is_dir():
        return []
    return [
        Violation(
            "unregistered-module", f"{ROOT_PACKAGE}.modules.{child.name}", "MODULE_DEPENDENCIES"
        )
        for child in sorted(modules_dir.iterdir())
        if child.is_dir()
        and not child.name.startswith(("_", "."))
        and child.name not in MODULE_DEPENDENCIES
    ]


def find_violations(src_root: Path) -> list[Violation]:
    """Analyse every Python file under ``src_root/tsi`` and return all rule violations."""
    violations: list[Violation] = []
    for path in sorted((src_root / ROOT_PACKAGE).rglob("*.py")):
        module, is_package = module_name(path, src_root)
        source = locate(module)
        if source is None:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for target in sorted(set(imported_names(tree, module, is_package))):
            rule = _check(source, module, target)
            if rule is not None:
                violations.append(Violation(rule, module, target))
    violations.extend(_unregistered_modules(src_root))
    return violations


def _check_experiment_import(target: str) -> str | None:
    """Rules for ``experiments/``: composition-like code with a restricted view of the modules."""
    if _is_or_inside(target, GROUND_TRUTH_CONTRACT):
        return "ground-truth-isolation"
    dest = locate(target)
    if dest is None or dest.kind != "module":
        return None  # shared kernel, bootstrap and third-party libraries are fine
    if dest.name in ADAPTER_MODULES or dest.layer == "contracts":
        return None
    if dest.name == "evaluation" and dest.layer == "application":
        return None
    if dest.name == "detection" and dest.layer in {"baselines", "candidates"}:
        return None
    return "experiment-boundary"


def find_experiment_violations(experiments_root: Path) -> list[Violation]:
    """Analyse Python files under ``experiments/``; a missing directory means no violations."""
    if not experiments_root.is_dir():
        return []
    violations: list[Violation] = []
    for path in sorted(experiments_root.rglob("*.py")):
        module, is_package = module_name(path, experiments_root.parent)
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for target in sorted(set(imported_names(tree, module, is_package))):
            rule = _check_experiment_import(target)
            if rule is not None:
                violations.append(Violation(rule, module, target))
    return violations


def find_cycles(graph: Mapping[str, frozenset[str]]) -> list[list[str]]:
    """Return dependency cycles (each as a list of nodes); empty when the graph is acyclic."""
    cycles: list[list[str]] = []
    done: set[str] = set()

    def visit(node: str, stack: list[str]) -> None:
        if node in stack:
            cycles.append([*stack[stack.index(node) :], node])
            return
        if node in done:
            return
        for dependency in sorted(graph.get(node, frozenset())):
            visit(dependency, [*stack, node])
        done.add(node)

    for name in sorted(graph):
        visit(name, [])
    return cycles
