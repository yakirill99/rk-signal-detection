"""Абстенция: coverage/risk по порогу уверенности τ.

Триал принимается, если max(p) ≥ τ. coverage = принятые/все, risk = ошибки
среди принятых. Рабочая точка — максимальное покрытие при риске ≤ max_risk
(ТЗ §2.4 п.4). Формула попадает в отчёт дословно.
"""

from __future__ import annotations

import numpy as np


def coverage_risk(
    probs: np.ndarray, y_true: np.ndarray, taus: np.ndarray | list[float] | tuple[float, ...]
) -> list[dict[str, float]]:
    """Кривая coverage/risk по сетке порогов taus.

    probs: (n_trials, n_classes); y_true: (n_trials,).
    Возвращает список {tau, coverage, risk, n_accepted} — точки кривой.
    """
    probs = np.asarray(probs)
    y_true = np.asarray(y_true)
    pred = np.argmax(probs, axis=1)
    conf = probs.max(axis=1)
    correct = pred == y_true
    out: list[dict[str, float]] = []
    for tau in taus:
        accepted = conf >= tau
        n_acc = int(accepted.sum())
        cov = n_acc / probs.shape[0] if probs.shape[0] else 0.0
        # risk: доля ошибок среди принятых; при нуле принятых — 1.0 (максимум)
        risk = float(np.mean(~correct[accepted])) if n_acc else 1.0
        out.append(
            {
                "tau": round(float(tau), 4),
                "coverage": round(cov, 6),
                "risk": round(risk, 6),
                "n_accepted": n_acc,
            }
        )
    return out


def working_point(
    points: list[dict[str, float]], max_risk: float = 0.05
) -> dict[str, float] | None:
    """Максимальное покрытие при risk ≤ max_risk; None, если ни одна точка не проходит.

    Из всех точек с risk ≤ max_risk берётся точка с максимальным coverage
    (при равенстве — минимальный tau). Точка обрабатывается в API как отсутствие.
    """
    ok = [p for p in points if p["risk"] <= max_risk + 1e-12]
    if not ok:
        return None
    best = max(ok, key=lambda p: (p["coverage"], -p["tau"]))
    return dict(best)


def command_rate(coverage: float, commands_per_min: float = 20.0) -> float:
    """Сколько команд в минуту даёт такое покрытие (допущение: cpmin из конфига)."""
    return float(coverage * commands_per_min)


__all__ = ["coverage_risk", "working_point", "command_rate"]
