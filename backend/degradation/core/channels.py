"""A2: выпадение каналов — случайное, прицельное, интерполяция соседями.

Дропнутый канал становится строго нулевым (это и есть «отказ электрода»).
Интерполяция — среднее по 3 ближайшим по координатам 10–20 из сохранившихся.
Координаты задаются статической таблицей (ТЗ §2.2, FR-4.1).
"""

from __future__ import annotations

import numpy as np

# Статические координаты 10–20 (нормированные единицы, нос вверх, лево слева).
CH_POS_10_20: dict[str, tuple[float, float]] = {
    "Fp1": (-0.3, 0.9),
    "Fp2": (0.3, 0.9),
    "Fpz": (0.0, 0.9),
    "F7": (-0.6, 0.55),
    "F3": (-0.35, 0.55),
    "Fz": (0.0, 0.55),
    "F4": (0.35, 0.55),
    "F8": (0.6, 0.55),
    "FC5": (-0.45, 0.3),
    "FC1": (-0.15, 0.3),
    "FC2": (0.15, 0.3),
    "FC6": (0.45, 0.3),
    "T7": (-0.8, 0.15),
    "C3": (-0.35, 0.0),
    "Cz": (0.0, 0.0),
    "C4": (0.35, 0.0),
    "T8": (0.8, 0.15),
    "CP5": (-0.45, -0.3),
    "CP1": (-0.15, -0.3),
    "CP2": (0.15, -0.3),
    "CP6": (0.45, -0.3),
    "P7": (-0.6, -0.55),
    "P3": (-0.35, -0.55),
    "Pz": (0.0, -0.55),
    "P4": (0.35, -0.55),
    "P8": (0.6, -0.55),
    "PO3": (-0.2, -0.75),
    "PO4": (0.2, -0.75),
    "O1": (-0.25, -0.9),
    "Oz": (0.0, -0.9),
    "O2": (0.25, -0.9),
    # EEGMMIDB (64 канала): стандартный montage BCI2000
    "AFz": (0.0, 0.75),
    "AF7": (-0.5, 0.7),
    "AF8": (0.5, 0.7),
    "FC3": (-0.25, 0.3),
    "FC4": (0.25, 0.3),
    "FT9": (-0.75, 0.15),
    "FT10": (0.75, 0.15),
    "C1": (-0.1, 0.0),
    "C2": (0.1, 0.0),
    "C5": (-0.55, 0.0),
    "C6": (0.55, 0.0),
    "CP3": (-0.25, -0.3),
    "CPz": (0.0, -0.3),
    "CP4": (0.25, -0.3),
    "P1": (-0.15, -0.55),
    "P2": (0.15, -0.55),
    "P5": (-0.5, -0.55),
    "P6": (0.5, -0.55),
    "PO7": (-0.5, -0.75),
    "PO8": (0.5, -0.75),
    "POz": (0.0, -0.75),
    "Iz": (0.0, -1.0),
}


def _positions(ch_names: tuple[str, ...] | list[str]) -> np.ndarray:
    """Координаты каналов; неизвестные получают уникальную позицию вне головы."""
    pos = np.empty((len(ch_names), 2))
    used: set[tuple[float, float]] = set()
    for i, ch in enumerate(ch_names):
        key = ch.upper().replace("EEG ", "").replace("-REF", "").strip()
        if key in CH_POS_10_20:
            pos[i] = CH_POS_10_20[key]
        else:
            # неизвестный канал: раскладываем по окружности, чтобы не склеивались
            angle = 2 * np.pi * (i / max(len(ch_names), 1))
            pos[i] = (1.5 * np.cos(angle), 1.5 * np.sin(angle) + 2.0)
        used.add(tuple(pos[i]))
    return pos


def drop_random(
    x: np.ndarray, ch_names: tuple[str, ...], frac: float, rng: np.random.Generator
) -> tuple[np.ndarray, tuple[str, ...]]:
    """Обнулить случайные frac каналов. Возвращает (новый массив, имена дропнутых).

    x: (n_ch, n_times) или (n_trials, n_ch, n_times); форма не меняется.
    frac=0 — массив идентичен исходному (копия).
    """
    x = np.asarray(x)
    if x.ndim == 2:
        n_ch = x.shape[0]
        axis_ch = 0
    elif x.ndim == 3:
        n_ch = x.shape[1]
        axis_ch = 1
    else:
        raise ValueError(f"ожидался 2D или 3D массив, получен {x.ndim}D")
    if n_ch != len(ch_names):
        raise ValueError(f"ch_names ({len(ch_names)}) не совпадает с числом каналов ({n_ch})")
    k = int(round(frac * n_ch))
    k = min(max(k, 0), n_ch)
    out = x.copy()
    if k == 0:
        return out, ()
    dropped_idx = rng.choice(n_ch, size=k, replace=False)
    dropped_idx.sort()
    if axis_ch == 0:
        out[dropped_idx, :] = 0.0
    else:
        out[:, dropped_idx, :] = 0.0
    return out, tuple(ch_names[i] for i in dropped_idx)


def drop_targeted(
    x: np.ndarray, ch_names: tuple[str, ...], targets: tuple[str, ...] | list[str]
) -> tuple[np.ndarray, tuple[str, ...]]:
    """Обнулить именованные каналы (например, C3/Cz/C4). Отсутствующие игнорируются."""
    x = np.asarray(x)
    idx_map = {name: i for i, name in enumerate(ch_names)}
    out = x.copy()
    dropped: list[str] = []
    for t in targets:
        if t in idx_map:
            i = idx_map[t]
            if x.ndim == 2:
                out[i, :] = 0.0
            else:
                out[:, i, :] = 0.0
            dropped.append(t)
    return out, tuple(dropped)


def interpolate_dropped(
    x: np.ndarray, ch_names: tuple[str, ...], dropped: tuple[str, ...]
) -> np.ndarray:
    """Заменить нули дропнутых каналов средним по 3 ближайшим соседям по координатам.

    x: (n_ch, n_times) или (n_trials, n_ch, n_times). NaN на выходе исключены:
    если соседей меньше трёх — берутся сколько есть; если ноль — канал остаётся нулевым.
    """
    x = np.asarray(x)
    idx_map = {name: i for i, name in enumerate(ch_names)}
    pos = _positions(ch_names)
    out = x.copy()
    dropped_set = {d for d in dropped if d in idx_map}
    if not dropped_set:
        return out
    kept_idx = [i for i, name in enumerate(ch_names) if name not in dropped_set]
    if not kept_idx:
        return out
    kept_pos = pos[kept_idx]
    for name in dropped_set:
        i = idx_map[name]
        d = np.linalg.norm(kept_pos - pos[i], axis=1)
        order = np.argsort(d, kind="stable")[:3]
        neighbors = [kept_idx[j] for j in order]
        if x.ndim == 2:
            out[i, :] = np.mean(
                x[
                    neighbors,
                    :,
                ],
                axis=0,
            )
        else:
            out[:, i, :] = np.mean(x[:, neighbors, :], axis=1)
    return out
