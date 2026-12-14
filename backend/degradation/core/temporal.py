"""A4: потеря пакетов — случайные непрерывные пропуски длиной gap_ms.

Два режима заполнения: "zoh" (zero-order hold — последний валидный отсчёт) и
"nan" (NaN + последующая линейная интерполяция по валидным соседям).
rng передаётся аргументом (ADR-0001).
"""

from __future__ import annotations

import numpy as np


def apply_packet_loss(
    x: np.ndarray,
    sfreq: float,
    gap_ms: float,
    mode: str = "zoh",
    rng: np.random.Generator | None = None,
    gap_rate: float = 0.1,
    n_gaps: int | None = None,
) -> np.ndarray:
    """Применить случайные пропуски сигнала длиной gap_ms каждый.

    x: (n_ch, n_times) или (n_trials, n_ch, n_times).
    mode="zoh": пропущенный участок заполняется последним валидным отсчётом;
    mode="nan": NaN, которые затем линейно интерполируются (NaN не остаётся).
    gap_ms=0 — возврат копии без изменений.
    n_gaps: фиксированное число пакетов (приоритет над gap_rate); None → по gap_rate.
    При n_gaps фиксированном доля порчи = n_gaps*gap_ms*sfreq/1000/n_times —
    деградация монотонно растёт с длиной пакета (в отличие от фиксированной доли,
    которая при больших gap_ms даёт 0 пакетов и «отменяет» деградацию).
    """
    x = np.asarray(x)
    if gap_ms <= 0:
        return x.copy()
    if mode not in ("zoh", "nan"):
        raise ValueError(f"неизвестный режим {mode!r}, ожидался 'zoh' или 'nan'")
    if rng is None:
        rng = np.random.default_rng(0)

    n_times = x.shape[-1]
    gap_n = int(round(gap_ms * sfreq / 1000.0))
    gap_n = min(gap_n, n_times)
    out = x.copy()

    # число пакетов: фиксированное или из доли
    if n_gaps is not None:
        count = max(int(n_gaps), 0)
    else:
        total_missing = int(round(gap_rate * n_times))
        count = total_missing // max(gap_n, 1)
    if count == 0 or gap_n == 0:
        return out

    # случайные старты пакетов без пересечений (жадно)
    starts = rng.integers(0, max(n_times - gap_n, 1), size=count * 3)
    starts = np.sort(np.unique(starts))
    chosen: list[int] = []
    last_end = -1
    need = count
    for s in starts:
        if need == 0:
            break
        if s > last_end:
            chosen.append(int(s))
            last_end = s + gap_n - 1
            need -= 1

    mask = np.zeros(n_times, dtype=bool)
    for s in chosen:
        mask[s : s + gap_n] = True

    if mode == "zoh":
        if x.ndim == 2:
            _zoh(out, mask)
        else:
            for k in range(x.shape[0]):
                _zoh(out[k], mask)
    else:  # nan + интерполяция
        if x.ndim == 2:
            _nan_interp(out, mask)
        else:
            for k in range(x.shape[0]):
                _nan_interp(out[k], mask)
    return out


def _zoh(x2d: np.ndarray, mask: np.ndarray) -> None:
    """Zero-order hold по строкам (каналам) для 2D-массива (n_ch, n_times)."""
    valid = np.where(~mask)[0]
    if len(valid) == 0:
        return
    for start_idx in np.where(mask)[0]:
        prev = valid[valid < start_idx]
        x2d[:, start_idx] = x2d[:, prev[-1]] if len(prev) else x2d[:, valid[0]]


def _nan_interp(x2d: np.ndarray, mask: np.ndarray) -> None:
    """NaN на пропусках + линейная интерполяция по валидным соседям."""
    x2d[:, mask] = np.nan
    valid_t = np.where(~mask)[0]
    if len(valid_t) == 0:
        x2d[:, mask] = 0.0
        return
    all_t = np.arange(x2d.shape[1])
    for ch in range(x2d.shape[0]):
        x2d[ch] = np.interp(all_t, valid_t, x2d[ch, valid_t])
    # гарантируем отсутствие NaN на краях
    if np.isnan(x2d).any():
        x2d[np.isnan(x2d)] = 0.0
