"""A3: дрейф базовой линии и сетевая наводка 50 Гц.

Дрейф — линейный + медленный синус с амплитудой alpha·σ сигнала (σ по каналу).
Наводка — 50 Гц с заданными гармониками, амплитуда в долях σ сигнала.
rng передаётся аргументом (ADR-0001).
"""

from __future__ import annotations

import numpy as np


def add_baseline_drift(
    x: np.ndarray, alpha: float, rng: np.random.Generator, sfreq: float = 250.0
) -> np.ndarray:
    """Добавить дрейф: линейный тренд + синус 0.1–0.5 Гц, амплитуда alpha·σ по каналу.

    x: (n_ch, n_times) или (n_trials, n_ch, n_times). Форма и dtype сохраняются.
    Амплитуда дрейфа измеряется в полосе <1 Гц (см. тест test_drift.py).
    """
    x = np.asarray(x)
    n_times = x.shape[-1]
    t = np.arange(n_times) / sfreq
    # случайные параметры дрейфа в разумных пределах
    f_sin = rng.uniform(0.1, 0.5)
    phase = rng.uniform(0.0, 2 * np.pi)
    slope_sign = float(rng.choice([-1.0, 1.0]))
    # σ сигнала по каждому каналу, форма (..., 1) — broadcasting с (n_times,)
    sigma = np.std(x, axis=-1, keepdims=True)
    # линейная часть: от -0.5 до +0.5 вдоль эпохи; синус — медленный
    lin = slope_sign * (t / max(t[-1], 1e-9) - 0.5)
    sin = np.sin(2 * np.pi * f_sin * t + phase)
    wave = (0.5 * lin + 0.5 * sin).reshape((1,) * (x.ndim - 1) + (n_times,))
    drift = alpha * sigma * wave
    return np.asarray((x + drift).astype(x.dtype, copy=False))


def add_line_noise(
    x: np.ndarray,
    sfreq: float,
    amp: float,
    freq: float = 50.0,
    harmonics: tuple[int, ...] = (3,),
    rng: np.random.Generator | None = None,
) -> np.ndarray:
    """Добавить сетевую наводку freq Гц с гармониками, амплитуда amp·σ по каналу.

    Гармоники задаются множителями (3 → 150 Гц). Амплитуда основной гармоники —
    amp·σ, каждой следующей — вдвое меньше. Фаза случайна, если передан rng.
    """
    x = np.asarray(x)
    n_times = x.shape[-1]
    t = np.arange(n_times) / sfreq
    # σ по каналам/триалам: (..., 1) — broadcasting с (n_times,)
    sigma = np.std(x, axis=-1, keepdims=True)
    carrier = np.zeros_like(t)
    a = amp
    for h in (1, *harmonics):
        phase = rng.uniform(0.0, 2 * np.pi) if rng is not None else 0.0
        carrier = carrier + a * np.sin(2 * np.pi * freq * h * t + phase)
        a = a / 2.0
    wave = carrier.reshape((1,) * (x.ndim - 1) + (n_times,))
    noise = sigma * wave  # (..., n_times) через broadcasting
    return (x + noise).astype(x.dtype, copy=False)
