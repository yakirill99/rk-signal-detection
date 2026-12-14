"""Метрики качества: accuracy, Cohen's kappa, macro-F1, бутстрап-ДИ.

Бутстрап — стратифицированный ресэмплинг по триалам (1000 итераций, seed).
ДИ для accuracy=1.0 корректен на границе: биномиальная поправка Уилсона при
нулевом разбросе ресэмплинга (план T3.2, КП).
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np


def accuracy(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Доля верных предсказаний."""
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    if y_true.size == 0:
        raise ValueError("пустые метки")
    return float(np.mean(y_true == y_pred))


def cohen_kappa(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Cohen's kappa: согласие с поправкой на случайность."""
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    classes = np.unique(np.concatenate([y_true, y_pred]))
    n = y_true.size
    if n == 0:
        raise ValueError("пустые метки")
    po = float(np.mean(y_true == y_pred))
    pe = float(sum(np.mean(y_true == c) * np.mean(y_pred == c) for c in classes))
    if pe >= 1.0 - 1e-12:
        return 1.0 if po >= 1.0 - 1e-12 else 0.0
    return (po - pe) / (1.0 - pe)


def macro_f1(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Macro-F1: среднее F1 по классам (без взвешивания по частоте)."""
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    classes = np.unique(y_true)
    if classes.size == 0:
        raise ValueError("пустые метки")
    f1s = []
    for c in classes:
        tp = float(np.sum((y_true == c) & (y_pred == c)))
        fp = float(np.sum((y_true != c) & (y_pred == c)))
        fn = float(np.sum((y_true == c) & (y_pred != c)))
        if tp + fp + fn == 0:
            f1s.append(0.0)
            continue
        prec = tp / (tp + fp) if tp + fp > 0 else 0.0
        rec = tp / (tp + fn) if tp + fn > 0 else 0.0
        f1s.append(2 * prec * rec / (prec + rec) if prec + rec > 0 else 0.0)
    return float(np.mean(f1s))


def _wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Интервал Уилсона для биномиальной доли — корректен на границах (0 и 1)."""
    if n == 0:
        return 0.0, 1.0
    p = k / n
    denom = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / denom
    half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def bootstrap_ci(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    metric: Callable[[np.ndarray, np.ndarray], float],
    n: int = 1000,
    seed: int = 42,
) -> tuple[float, float]:
    """95% бутстрап-ДИ метрики; стратифицированный ресэмплинг по триалам.

    Если разброс ресэмплинга нулевой (например accuracy=1.0), ДИ не вырождается
    в точку: используется интервал Уилсона как честная граница (план T3.2).
    """
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    rng = np.random.default_rng(seed)
    classes = np.unique(y_true)
    stats = np.empty(n)
    for b in range(n):
        idx_parts = []
        for c in classes:
            idx_c = np.where(y_true == c)[0]
            idx_parts.append(rng.choice(idx_c, size=idx_c.size, replace=True))
        idx = np.concatenate(idx_parts)
        stats[b] = metric(y_true[idx], y_pred[idx])
    lo, hi = np.percentile(stats, [2.5, 97.5])
    if float(stats.std()) < 1e-12:
        # вырожденный случай: биномиальная граница
        point = metric(y_true, y_pred)
        if metric in (accuracy,) or point in (0.0, 1.0):
            wlo, whi = _wilson_interval(int(round(point * y_true.size)), y_true.size)
            return float(wlo), float(whi)
    return float(lo), float(hi)


def metrics_with_ci(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    n_bootstrap: int = 1000,
    seed: int = 42,
) -> dict[str, float | int]:
    """Полный набор: accuracy, kappa, macro-F1 + 95% ДИ accuracy. Число триалов n."""
    acc = accuracy(y_true, y_pred)
    kap = cohen_kappa(y_true, y_pred)
    f1 = macro_f1(y_true, y_pred)
    lo, hi = bootstrap_ci(y_true, y_pred, accuracy, n=n_bootstrap, seed=seed)
    return {
        "accuracy": round(acc, 6),
        "kappa": round(kap, 6),
        "macro_f1": round(f1, 6),
        "ci_lo": round(lo, 6),
        "ci_hi": round(hi, 6),
        "n": int(y_true.size),
    }


__all__ = [
    "accuracy",
    "cohen_kappa",
    "macro_f1",
    "bootstrap_ci",
    "metrics_with_ci",
]
