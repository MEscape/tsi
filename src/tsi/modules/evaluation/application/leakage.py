"""Leakage checks of experiment E0 that need a detector.

See docs/experiments/evaluation_protocol.md.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from tsi.modules.detection.contracts import Alarm
from tsi.modules.evaluation.application.runner import DetectorFactory, feed
from tsi.modules.simulation.contracts import ObservationRun
from tsi.shared.domain.model import ObservationBatch, ObservationStatus


def _signature(alarms: list[Alarm]) -> dict[tuple[int, str, frozenset[str]], float]:
    return {(a.step, a.kind, frozenset(a.channels)): a.score for a in alarms}


def identifier_invariance(
    factory: DetectorFactory, run: ObservationRun, seed: int, chunk_rows: int = 100
) -> list[str]:
    """Rename and reorder the channels at random; the detector's alarms must be the same up to the
    renaming. A detector that reads meaning out of identifiers or column positions fails.

    Returns human-readable differences (empty means the check passed).
    """
    batch = run.observations
    rng = np.random.default_rng(seed)
    order = rng.permutation(batch.n_channels)
    new_ids = tuple(f"z{k}" for k in rng.permutation(batch.n_channels))
    renamed = ObservationBatch(new_ids, batch.times, batch.values[:, order], batch.status[:, order])
    back = {new_ids[j]: batch.channel_ids[order[j]] for j in range(batch.n_channels)}

    original = _signature(feed(factory(run.channels), run, chunk_rows))
    declared = {channel.id: channel for channel in run.channels}
    shuffled_channels = tuple(
        replace(declared[batch.channel_ids[order[j]]], id=new_ids[j])
        for j in range(batch.n_channels)
    )
    shuffled_run = ObservationRun(
        scenario_hash=run.scenario_hash,
        entities=run.entities,
        channels=shuffled_channels,
        declared_relations=run.declared_relations,
        observations=renamed,
    )
    mapped = {
        (step, kind, frozenset(back[c] for c in channels)): score
        for (step, kind, channels), score in _signature(
            feed(factory(shuffled_channels), shuffled_run, chunk_rows)
        ).items()
    }

    problems: list[str] = []
    for missing in sorted(original.keys() - mapped.keys(), key=lambda k: k[0])[:5]:
        problems.append(f"alarm lost after shuffling: {missing}")
    for extra in sorted(mapped.keys() - original.keys(), key=lambda k: k[0])[:5]:
        problems.append(f"alarm appeared after shuffling: {extra}")
    for common in original.keys() & mapped.keys():
        if not np.isclose(original[common], mapped[common], rtol=1e-6, atol=1e-9):
            problems.append(f"score changed after shuffling: {common}")
            break
    return problems


def metadata_is_label_free(run: ObservationRun) -> bool:
    """True if everything other than the values is constant, hence cannot predict a label.

    Today the simulator emits regular timestamps and no missing cells. Once missingness and outages
    exist (S5, S6) this check must become a classifier-based test (protocol E0: AUROC below 0.55).
    """
    batch = run.observations
    regular = np.unique(np.diff(batch.times)).size <= 1
    complete = bool(np.all(batch.status == ObservationStatus.OK))
    return regular and complete
