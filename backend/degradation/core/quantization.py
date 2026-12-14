"""A5 (stretch): квантование АЦП по динамическому диапазону канала.

bits=16 практически не изменяет сигнал; bits=6 даёт грубую сетку ≤ 2^6 уровней.
"""

from __future__ import annotations

import numpy as np


def quantize(x: np.ndarray, bits: int) -> np.ndarray:
    """Квантировать сигнал по динамическому диапазону каждого канала.

    x: (n_ch, n_times) или (n_trials, n_ch, n_times).
    Диапазон — min/max по времени для каждого канала каждого триала; сетка —
    2^bits уровней. Число уникальных значений на канал ≤ 2^bits.
    """
    x = np.asarray(x)
    if bits < 1:
        raise ValueError("bits должен быть ≥ 1")
    lo = x.min(axis=-1, keepdims=True)
    hi = x.max(axis=-1, keepdims=True)
    span = hi - lo
    span = np.where(span < 1e-12, 1.0, span)
    levels = 2**bits
    scaled = (x - lo) / span * (levels - 1)
    q = np.round(scaled) / (levels - 1) * span + lo
    return np.asarray(q.astype(x.dtype, copy=False))
