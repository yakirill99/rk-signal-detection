"""A1: аддитивный шум — белый и розовый (1/f).

SNR задаётся по мощности в полосе 8–30 Гц (не по полному сигналу!), иначе уровни
«10 дБ» на разных датасетах несравнимы (ТЗ §2.2). Розовый шум получается фильтрацией
белого (не FFT-хаком с непонятной нормировкой).

Все функции принимают rng: np.random.Generator аргументом — детерминизм свипа
держится на явной передаче источника случайности (ADR-0001).
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from scipy import signal


def _bandpower(x: np.ndarray, sfreq: float, band: tuple[float, float]) -> float:
    """Мощность сигнала в полосе через полосовую фильтрацию (Баттерворт 4-го порядка)."""
    lo, hi = band
    if hi >= sfreq / 2:
        hi = sfreq / 2 - 0.5
    sos = signal.butter(4, [lo, hi], btype="bandpass", fs=sfreq, output="sos")
    xf = signal.sosfiltfilt(sos, x, axis=-1)
    return float(np.mean(xf**2))


def measure_snr_db(
    x_clean: np.ndarray,
    x_noisy: np.ndarray,
    band: tuple[float, float] = (8, 30),
    sfreq: float = 250.0,
) -> float:
    """Измерить SNR = 10·log10(P_signal/P_noise) в полосе band.

    x_clean, x_noisy: (..., n_times). Возвращает SNR по мощности в полосе.
    """
    noise = x_noisy - x_clean
    p_sig = _bandpower(x_clean, sfreq, band)
    p_noise = _bandpower(noise, sfreq, band)
    if p_noise <= 1e-30:
        return 60.0
    return 10.0 * float(np.log10(p_sig / p_noise))


def _add_noise(
    x: np.ndarray,
    snr_db: float,
    rng: np.random.Generator,
    sfreq: float,
    band: tuple[float, float],
    synth: Callable[[np.random.Generator, tuple[int, ...]], np.ndarray],
) -> np.ndarray:
    """Общий каркас: сгенерировать шум, измерить мощность в полосе, отмасштабировать.

    Шум ограничивается полосой band перед масштабированием (ревью, вопрос 3):
    кэш-сигнал уже препроцессирован в полосу (≈98 % мощности в 8–30 Гц),
    широкополосный шум с калибровкой «в полосе» выливал 82 % энергии вне
    полосы, где нет сигнала, и задавливал CSP-признаки при формально
    корректном SNR — деградация была артефактом модели шума, а не свойством
    MI-BCI. Полосовой шум — честная модель наводки: помеха живёт там же,
    где и полезный сигнал.
    """
    noise = synth(rng, x.shape)
    # ограничить шум полосой (zero-phase, форма сохраняется)
    lo, hi = band
    if hi >= sfreq / 2:
        hi = sfreq / 2 - 0.5
    sos = signal.butter(4, [lo, hi], btype="bandpass", fs=sfreq, output="sos")
    noise = signal.sosfiltfilt(sos, noise, axis=-1)
    noise = noise.astype(x.dtype, copy=False)
    p_sig_band = _bandpower(x, sfreq, band)
    p_noise_band = _bandpower(noise, sfreq, band)
    if p_noise_band <= 1e-30 or p_sig_band <= 1e-30:
        # вырожденный случай: сигнал в полосе отсутствует — шум не добавляем
        return x.copy()
    # целевая мощность шума в полосе из SNR: p_noise_target = p_sig / 10^(snr/10)
    p_noise_target = p_sig_band / (10.0 ** (snr_db / 10.0))
    scale = float(np.sqrt(p_noise_target / p_noise_band))
    return x + scale * noise


def add_white_noise(
    x: np.ndarray,
    snr_db: float,
    rng: np.random.Generator,
    sfreq: float = 250.0,
    band: tuple[float, float] = (8, 30),
) -> np.ndarray:
    """Добавить белый гауссов шум с заданным SNR в полосе band.

    x: (n_ch, n_times) или (n_trials, n_ch, n_times). Форма и dtype сохраняются.
    """
    x = np.asarray(x)
    return _add_noise(
        x,
        snr_db,
        rng,
        sfreq,
        band,
        lambda r, shape: r.standard_normal(shape),
    )


def _pink_filter(sfreq: float) -> np.ndarray:
    """БИХ-фильтр для розового шума: спад −3 дБ/окт аппроксимирован каскадом.

    Классическая схема Paul Kellet (сглаженный 1/f) собрана через sos-фильтры:
    два однополюсных lowpass на низкой частоте дают нужный наклон спектра.
    """
    sos = np.array(
        [
            [1.0, -1.0, 0.0, 1.0, -0.9967, 0.0],
            [1.0, 0.0, 0.0, 1.0, -0.9850, 0.0],
            [1.0, 0.0, 0.0, 1.0, -0.9500, 0.0],
        ]
    )
    return sos


def add_pink_noise(
    x: np.ndarray,
    snr_db: float,
    rng: np.random.Generator,
    sfreq: float = 250.0,
    band: tuple[float, float] = (8, 30),
) -> np.ndarray:
    """Добавить розовый (1/f) шум с заданным SNR в полосе band.

    Розовый шум = белый, пропущенный через фильтр со спадом ~−3 дБ/окт;
    затем масштабируется до нужной мощности в полосе 8–30 Гц.
    """
    x = np.asarray(x)

    def synth(r: np.random.Generator, shape: tuple[int, ...]) -> np.ndarray:
        white = r.standard_normal(shape)
        sos = _pink_filter(sfreq)
        return signal.sosfilt(sos, white, axis=-1)

    return _add_noise(x, snr_db, rng, sfreq, band, synth)
