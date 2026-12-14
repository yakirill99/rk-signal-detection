"""Свип: python -m degradation.sweep --config configs/demo.yaml.

Пакет-обёртка: вся логика в degradation.core.sweep (чистая, ADR-0001),
сюда вынесен только CLI и запись артефактов через services.store.
"""

from degradation.core.sweep import (
    ABSTAIN_TAUS,
    AXES,
    RunResult,
    SubjectData,
    apply_degradation,
    channel_importance,
    config_hash,
    degradation_seed,
    failure_point,
    iter_sweep,
    run_cell,
)

__all__ = [
    "AXES",
    "ABSTAIN_TAUS",
    "RunResult",
    "SubjectData",
    "apply_degradation",
    "channel_importance",
    "config_hash",
    "degradation_seed",
    "failure_point",
    "iter_sweep",
    "run_cell",
]
