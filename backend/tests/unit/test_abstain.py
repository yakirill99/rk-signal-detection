"""Тесты абстенции: tau=0 → coverage=1, монотонность coverage, рабочая точка."""

from __future__ import annotations

import numpy as np

from degradation.core.abstain import command_rate, coverage_risk, working_point


def _probs(
    n: int = 200, acc: float = 0.6, n_classes: int = 4, seed: int = 0
) -> tuple[np.ndarray, np.ndarray]:
    """Синтетические вероятности с заданной точностью и разделением уверенности."""
    rng = np.random.default_rng(seed)
    y = rng.integers(0, n_classes, size=n)
    probs = rng.dirichlet(np.ones(n_classes) * 0.8, size=n)
    flip = rng.random(n) > acc
    for i in range(n):
        np.argmax(probs[i])
        if not flip[i]:
            probs[i] *= 0.3
            probs[i, y[i]] += 0.7
            probs[i] /= probs[i].sum()
        else:
            wrong = (y[i] + rng.integers(1, n_classes)) % n_classes
            probs[i] *= 0.3
            probs[i, wrong] += 0.7
            probs[i] /= probs[i].sum()
    return probs, y


def test_tau_zero_full_coverage() -> None:
    probs, y = _probs()
    pts = coverage_risk(probs, y, [0.0])
    assert pts[0]["coverage"] == 1.0
    # risk на tau=0 = общий error rate
    pred = np.argmax(probs, axis=1)
    err = float(np.mean(pred != y))
    assert pts[0]["risk"] == np.float64(err) or abs(pts[0]["risk"] - err) < 1e-9


def test_coverage_monotone_nonincreasing() -> None:
    probs, y = _probs(seed=42)
    taus = np.round(np.arange(0.30, 0.951, 0.05), 2)
    pts = coverage_risk(probs, y, taus)
    covs = [p["coverage"] for p in pts]
    assert all(covs[i] >= covs[i + 1] - 1e-9 for i in range(len(covs) - 1)), covs


def test_working_point_none_when_risk_high() -> None:
    """Если ни при одном tau риск ≤ 5% — None (обрабатывается в API)."""
    probs, y = _probs(acc=0.3, seed=1)  # точность 30%: риск всегда высок
    taus = np.round(np.arange(0.30, 0.951, 0.05), 2)
    pts = coverage_risk(probs, y, taus)
    wp = working_point(pts, max_risk=0.05)
    assert wp is None


def test_working_point_found() -> None:
    probs, y = _probs(acc=0.8, seed=2)
    taus = np.round(np.arange(0.30, 0.951, 0.05), 2)
    pts = coverage_risk(probs, y, taus)
    wp = working_point(pts, max_risk=0.15)
    assert wp is not None
    assert wp["risk"] <= 0.15 + 1e-9
    assert wp["coverage"] > 0


def test_command_rate() -> None:
    assert command_rate(0.75, 20.0) == 15.0
