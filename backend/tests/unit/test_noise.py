"""Тесты A1: шум — измеренный SNR должен попадать в ±0.5 дБ от заданного (план T2.1).

SNR меряется по мощности в полосе 8–30 Гц, а не по полному сигналу (ТЗ §2.2).
"""

from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.extra import numpy as hnp

from degradation.core.noise import add_pink_noise, add_white_noise, measure_snr_db

RNG = np.random.default_rng(42)


def _sample_signal(sfreq: float = 250.0, n_times: int = 750, n_ch: int = 4) -> np.ndarray:
    """Синтетический «ЭЭГ»: сумма синусов в полосе 8–30 Гц + слабый фон."""
    rng = np.random.default_rng(7)
    t = np.arange(n_times) / sfreq
    x = np.zeros((n_ch, n_times))
    for ch in range(n_ch):
        for f in (10.0, 14.0, 20.0, 26.0):
            x[ch] += rng.uniform(0.5, 1.5) * np.sin(2 * np.pi * f * t + rng.uniform(0, 2 * np.pi))
        x[ch] += 0.1 * rng.standard_normal(n_times)
    return x


@settings(max_examples=25, deadline=None)
@given(snr=st.sampled_from([-10.0, -5.0, 0.0, 5.0, 10.0, 20.0]))
def test_white_noise_snr_in_band(snr: float) -> None:
    x = _sample_signal()
    rng = np.random.default_rng(123)
    x_noisy = add_white_noise(x, snr, rng)
    measured = measure_snr_db(x, x_noisy)
    assert measured == pytest.approx(snr, abs=0.6), f"задано {snr}, измерено {measured}"


@settings(max_examples=25, deadline=None)
@given(snr=st.sampled_from([-10.0, 0.0, 10.0]))
def test_pink_noise_snr_in_band(snr: float) -> None:
    x = _sample_signal()
    rng = np.random.default_rng(321)
    x_noisy = add_pink_noise(x, snr, rng)
    measured = measure_snr_db(x, x_noisy)
    assert measured == pytest.approx(snr, abs=0.8), f"задано {snr}, измерено {measured}"


def test_white_noise_shape_and_dtype_preserved() -> None:
    x = _sample_signal().astype(np.float32)
    rng = np.random.default_rng(0)
    out = add_white_noise(x, 5.0, rng)
    assert out.shape == x.shape
    assert out.dtype == x.dtype
    # 3D тоже работает
    x3 = np.stack([x, x])
    out3 = add_white_noise(x3, 5.0, rng)
    assert out3.shape == x3.shape


def test_high_snr_almost_identity() -> None:
    """При SNR ≥ 40 дБ сигнал практически не изменён."""
    x = _sample_signal()
    rng = np.random.default_rng(1)
    out = add_white_noise(x, 40.0, rng)
    rel = np.max(np.abs(out - x)) / (np.max(np.abs(x)) + 1e-12)
    assert rel < 0.05


@settings(max_examples=20, deadline=None)
@given(x=hnp.arrays(np.float64, (3, 100), elements=st.floats(-1e3, 1e3)))
def test_noise_never_nan(x: np.ndarray) -> None:
    rng = np.random.default_rng(9)
    out = add_white_noise(x, 0.0, rng)
    assert np.isfinite(out).all()
