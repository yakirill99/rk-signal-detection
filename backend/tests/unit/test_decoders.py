"""Тесты декодеров: формы, суммы вероятностей, время fit (план T3.1)."""

from __future__ import annotations

import time

import numpy as np
import pytest

from degradation.core.decoders import DECODER_NAMES, make_decoder


def _synthetic(
    n_trials: int = 60, n_ch: int = 6, n_times: int = 200, n_classes: int = 3
) -> tuple[np.ndarray, np.ndarray]:
    """Синтетика с класс-специфичными паттернами в половине каналов."""
    rng = np.random.default_rng(0)
    y = rng.integers(0, n_classes, size=n_trials)
    t = np.arange(n_times) / 200.0
    x = rng.standard_normal((n_trials, n_ch, n_times)) * 0.1
    # паттерн каждого класса — свой частотный состав в нескольких каналах
    for k, c in enumerate(y):
        f = 8 + 4 * c
        amp = 1.0 if c == 0 else 1.5 if c == 1 else 2.0
        for ch in range(min(3, n_ch)):
            x[k, ch] += amp * np.sin(2 * np.pi * f * t + ch)
    return x, y


@pytest.mark.parametrize("name", DECODER_NAMES)
def test_decoder_fit_predict_proba(name: str) -> None:
    x, y = _synthetic(n_trials=60)
    model = make_decoder(name)
    model.fit(x, y)
    probs = model.predict_proba(x)
    assert probs.shape == (60, 3), f"{name}: {probs.shape}"
    sums = probs.sum(axis=1)
    assert np.allclose(sums, 1.0, atol=1e-6), f"{name}: суммы {sums[:3]}"
    assert np.isfinite(probs).all()
    # на трейне выше шанса (1/3): паттерны разделимы
    acc = float(np.mean(np.argmax(probs, axis=1) == y))
    assert acc > 0.6, f"{name}: train acc {acc}"


def test_total_fit_time_bounded() -> None:
    """Суммарное время fit всех четырёх ≤ 20 с на синтетике (КП T3.1 на 2а — там медленнее)."""
    x, y = _synthetic(n_trials=40, n_ch=8, n_times=250)
    t0 = time.perf_counter()
    for name in DECODER_NAMES:
        make_decoder(name).fit(x, y)
    assert time.perf_counter() - t0 < 20.0


def test_unknown_decoder_raises() -> None:
    with pytest.raises(ValueError, match="неизвестный декодер"):
        make_decoder("net")


def test_filterbank_shapes() -> None:
    from degradation.core.decoders import FilterBank

    x, _ = _synthetic(n_trials=5, n_ch=6, n_times=100)
    fb = FilterBank().fit(x)
    out = fb.transform(x)
    assert out.shape == (5, 6 * len(fb.bands), 100)


def test_csp_above_chance() -> None:
    """CSP на синтетике: train accuracy ≥ 0.5 (сигнал очевидно разделён)."""
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis

    from degradation.core.decoders import CSP

    x, y = _synthetic(n_trials=60, n_ch=4, n_times=200)
    csp = CSP(n_components=4).fit(x, y)
    feats = csp.transform(x)
    # 3 класса × (k/2 наибольших + k/2 наименьших) = 3 × 4 = 12 колонок
    assert feats.shape == (60, 12)
    clf = LinearDiscriminantAnalysis().fit(feats, y)
    assert float(np.mean(clf.predict(feats) == y)) > 0.5
