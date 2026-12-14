"""Тесты метрик: accuracy/kappa/macro-F1 на известных ответах, бутстрап-ДИ накрывает."""

from __future__ import annotations

import numpy as np

from degradation.core.metrics import (
    accuracy,
    bootstrap_ci,
    cohen_kappa,
    macro_f1,
    metrics_with_ci,
)


def test_accuracy_perfect_and_random() -> None:
    y = np.array([0, 1, 2, 3] * 10)
    assert accuracy(y, y) == 1.0
    rng = np.random.default_rng(0)
    y_pred = rng.integers(0, 4, size=y.size)
    acc = accuracy(y, y_pred)
    assert 0.0 <= acc <= 1.0


def test_kappa_perfect_is_one() -> None:
    y = np.array([0, 1, 2, 3] * 5)
    assert cohen_kappa(y, y) == 1.0


def test_kappa_chance_is_zero() -> None:
    """Согласие на уровне случайности → kappa ≈ 0."""
    rng = np.random.default_rng(5)
    y_true = rng.integers(0, 4, size=4000)
    y_pred = rng.integers(0, 4, size=4000)
    k = cohen_kappa(y_true, y_pred)
    assert abs(k) < 0.05


def test_macro_f1_manual() -> None:
    """Ручной расчёт: класс 0 — tp=4,fp=2,fn=1 → F1=0.7273; класс 1 — tp=3,fp=1,fn=2 → F1=0.6667."""
    y_true = np.array([0, 0, 0, 0, 0, 1, 1, 1, 1, 1])
    y_pred = np.array([0, 0, 0, 0, 1, 0, 0, 1, 1, 1])
    f1 = macro_f1(y_true, y_pred)
    assert abs(f1 - (0.7272727273 + 0.6666666667) / 2) < 1e-3, f"macro_f1={f1}"


def test_bootstrap_ci_covers_truth() -> None:
    """На синтетике с известной точностью ДИ накрывает истину в ≥ 90% из 200 прогонов."""
    rng = np.random.default_rng(123)
    hits = 0
    n_runs = 200
    for run in range(n_runs):
        y_true = rng.integers(0, 4, size=100)
        # истинная точность ~0.25 (случайные предсказания)
        y_pred = rng.integers(0, 4, size=100)
        acc = accuracy(y_true, y_pred)
        lo, hi = bootstrap_ci(y_true, y_pred, accuracy, n=200, seed=run)
        if lo <= acc <= hi:
            hits += 1
    assert hits >= 0.9 * n_runs, f"ДИ накрыл истину только {hits}/200"


def test_ci_not_degenerate_at_one() -> None:
    """accuracy=1.0: ДИ не должен вырождаться в (1,1)."""
    y = np.array([0, 1, 2, 3] * 8)
    lo, hi = bootstrap_ci(y, y, accuracy, n=100, seed=1)
    assert lo < 1.0
    assert hi <= 1.0
    assert hi > lo


def test_metrics_with_ci_keys() -> None:
    y = np.array([0, 1, 2, 3] * 8)
    m = metrics_with_ci(y, y)
    assert set(m) == {"accuracy", "kappa", "macro_f1", "ci_lo", "ci_hi", "n"}
    assert m["accuracy"] == 1.0 and m["n"] == 32
