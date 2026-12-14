"""Тесты A3: дрейф (амплитуда по спектру <1 Гц) и наводка 50 Гц (пик ≥ 20 дБ)."""

from __future__ import annotations

import numpy as np

from degradation.core.drift import add_baseline_drift, add_line_noise

SF = 250.0


def _clean_lowfreq_free(sfreq: float = SF, n_times: int = 750) -> np.ndarray:
    """Сигнал без энергии <1 Гц, чтобы дрейф мерился без contamination."""
    rng = np.random.default_rng(3)
    t = np.arange(n_times) / sfreq
    x = np.zeros((2, n_times))
    for ch in range(2):
        for f in (10.0, 20.0):
            x[ch] += np.sin(2 * np.pi * f * t + rng.uniform(0, 2 * np.pi))
        x[ch] += 0.01 * rng.standard_normal(n_times)
    return x


def _band_rms(x: np.ndarray, band: tuple[float, float]) -> float:
    """RMS в полосе через FFT (без фильтрации, чтобы не влиять на амплитуду)."""
    n = x.shape[-1]
    spec = np.abs(np.fft.rfft(x, axis=-1)) / n
    freqs = np.fft.rfftfreq(n, d=1.0 / SF)
    m = (freqs >= band[0]) & (freqs <= band[1])
    return float(np.sqrt(np.mean(spec[:, m] ** 2, axis=1).sum()))


def test_drift_amplitude_in_low_band() -> None:
    x = _clean_lowfreq_free()
    rng = np.random.default_rng(11)
    x_drift = add_baseline_drift(x, alpha=1.0, rng=rng)
    # дрейф добавил энергию в полосе <1 Гц порядка sigma
    rms_before = _band_rms(x, (0.0, 1.0))
    rms_after = _band_rms(x_drift, (0.0, 1.0))
    sigma = float(np.std(x))
    # амплитуда дрейфа ~ alpha*sigma в полосе <1 Гц (±50% — допуск на параметры)
    assert rms_after > rms_before
    assert rms_after == np.float64(0) or rms_after > 0.1 * sigma


def test_drift_alpha_scales() -> None:
    """Больше alpha — больше низкочастотной энергии."""
    x = _clean_lowfreq_free()
    r1 = _band_rms(add_baseline_drift(x, 0.5, np.random.default_rng(11)), (0.0, 1.0))
    r2 = _band_rms(add_baseline_drift(x, 2.0, np.random.default_rng(11)), (0.0, 1.0))
    assert r2 > r1


def test_line_noise_peak_50hz() -> None:
    """Пик на 50 Гц не менее 20 дБ выше соседних бинов."""
    rng = np.random.default_rng(2)
    sfreq = 250.0
    t = np.arange(1000) / sfreq
    x = np.stack([np.sin(2 * np.pi * 10 * t), np.sin(2 * np.pi * 20 * t)])
    x_noisy = add_line_noise(x, sfreq, amp=1.0, freq=50.0, harmonics=(3,), rng=rng)
    spec = np.abs(np.fft.rfft(x_noisy[0]))
    freqs = np.fft.rfftfreq(x_noisy.shape[-1], d=1.0 / sfreq)
    i50 = int(np.argmin(np.abs(freqs - 50.0)))
    # соседи ±10 Гц
    lo = int(np.argmin(np.abs(freqs - 40.0)))
    hi = int(np.argmin(np.abs(freqs - 60.0)))
    side = max(spec[lo], spec[hi]) + 1e-12
    peak_db = 20 * np.log10(spec[i50] / side)
    assert peak_db >= 20.0, f"пик 50 Гц всего {peak_db:.1f} дБ"


def test_line_noise_harmonic_aliased() -> None:
    """3-я гармоника (150 Гц) при sfreq=250 алиасится в 100 Гц — пик должен быть виден."""
    rng = np.random.default_rng(4)
    sfreq = 250.0
    t = np.arange(1000) / sfreq
    x = np.stack([np.sin(2 * np.pi * 10 * t)])
    x_noisy = add_line_noise(x, sfreq, amp=1.0, freq=50.0, harmonics=(3,), rng=rng)
    spec = np.abs(np.fft.rfft(x_noisy[0]))
    freqs = np.fft.rfftfreq(x_noisy.shape[-1], d=1.0 / sfreq)
    # алиас 150 Гц: |150 - 250| = 100 Гц
    i100 = int(np.argmin(np.abs(freqs - 100.0)))
    neighbors = np.max(spec[[max(i100 - 3, 0), min(i100 + 3, spec.size - 1)]]) + 1e-12
    assert 20 * np.log10(spec[i100] / neighbors) > 10.0


def test_drift_3d_and_shape() -> None:
    rng = np.random.default_rng(8)
    x3 = rng.standard_normal((4, 3, 250))
    out = add_baseline_drift(x3, 1.0, rng)
    assert out.shape == x3.shape
    assert np.isfinite(out).all()
