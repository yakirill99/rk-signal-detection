"""Доменные типы MI-Degradation-Lab.

Чистые dataclass-типы без I/O (ADR-0001): ядро деградаций, декодеров и метрик
обменивается только этими структурами и numpy-массивами.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass(frozen=True, slots=True)
class Epoch:
    """Одна эпоха ЭЭГ: X (n_ch, n_times), метка класса, каналы и частота дискретизации."""

    X: np.ndarray
    y: int
    ch_names: tuple[str, ...]
    sfreq: float
    subject: str
    dataset: str
    trial_idx: int = -1
    session: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "y": self.y,
            "ch_names": list(self.ch_names),
            "sfreq": self.sfreq,
            "subject": self.subject,
            "dataset": self.dataset,
            "trial_idx": self.trial_idx,
            "session": self.session,
            "shape": list(self.X.shape),
        }


@dataclass(frozen=True, slots=True)
class DegradationSpec:
    """Спецификация одной деградации: ось (a1..a5), уровень, параметры."""

    axis: str
    level: float
    params: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"axis": self.axis, "level": self.level, "params": self.params}


@dataclass(frozen=True, slots=True)
class Prediction:
    """Результат декодера: вероятности, класс, принятие по порогу и уверенность."""

    probs: np.ndarray
    predicted: int
    accepted: bool
    confidence: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "probs": [float(p) for p in self.probs],
            "predicted": int(self.predicted),
            "accepted": bool(self.accepted),
            "confidence": float(self.confidence),
        }


@dataclass(frozen=True, slots=True)
class Metrics:
    """Метрики качества декодирования с 95% бутстрап-ДИ."""

    accuracy: float
    kappa: float
    macro_f1: float
    ci_lo: float
    ci_hi: float
    n: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "accuracy": round(self.accuracy, 6),
            "kappa": round(self.kappa, 6),
            "macro_f1": round(self.macro_f1, 6),
            "ci_lo": round(self.ci_lo, 6),
            "ci_hi": round(self.ci_hi, 6),
            "n": self.n,
        }


@dataclass(frozen=True, slots=True)
class TrialPreview:
    """Ответ preview-эндпоинта: сигнал до/после и вероятности до/после."""

    signal_before: np.ndarray
    signal_after: np.ndarray
    probs_before: list[float]
    probs_after: list[float]
    predicted_before: int
    predicted_after: int
    accepted: bool
    tau: float
    y_true: int
    ch_names: tuple[str, ...]
    sfreq: float

    def to_dict(self) -> dict[str, Any]:
        def _round(x: list[float]) -> list[float]:
            return [round(v, 6) for v in x]

        return {
            "signal_before": _round([float(v) for v in self.signal_before]),
            "signal_after": _round([float(v) for v in self.signal_after]),
            "probs_before": _round(self.probs_before),
            "probs_after": _round(self.probs_after),
            "predicted_before": self.predicted_before,
            "predicted_after": self.predicted_after,
            "accepted": self.accepted,
            "tau": self.tau,
            "y_true": self.y_true,
            "ch_names": list(self.ch_names),
            "sfreq": self.sfreq,
        }
