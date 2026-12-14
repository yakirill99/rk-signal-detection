"""Свип: чистый генератор прогонов по сетке декодер × ось × уровень.

Чистые функции без I/O (ADR-0001): iter_sweep гоняет декодеры на деградированных
тестовых триалах, failure_point находит точку отказа, channel_importance —
важность каналов обнулением. Письмо артефактов — в services/store.py.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

import numpy as np

from degradation.core import abstain as abstain_mod
from degradation.core import channels as channels_mod
from degradation.core import drift as drift_mod
from degradation.core import noise as noise_mod
from degradation.core import quantization as quantization_mod
from degradation.core import temporal as temporal_mod
from degradation.core.decoders import make_decoder
from degradation.core.metrics import metrics_with_ci

# Оси деградации и уровни (ТЗ §2.2)
AXES: dict[str, dict[str, Any]] = {
    "a1": {
        "label": "Аддитивный шум",
        "unit": "дБ",
        "levels": [-10.0, -5.0, 0.0, 5.0, 10.0, 20.0],
        "level_desc": "SNR в полосе 8–30 Гц",
    },
    "a2": {
        "label": "Выпадение каналов",
        "unit": "%",
        "levels": [10.0, 25.0, 50.0],
        "level_desc": "доля обнулённых каналов",
    },
    "a2i": {
        "label": "Выпадение каналов (интерполяция)",
        "unit": "%",
        "levels": [10.0, 25.0, 50.0],
        "level_desc": "доля каналов, восстановленных от соседей",
    },
    "a3": {
        "label": "Дрейф и наводка",
        "unit": "σ",
        "levels": [0.5, 1.0, 2.0],
        "level_desc": "амплитуда дрейфа в долях σ",
    },
    "a4": {
        "label": "Потеря пакетов",
        "unit": "мс",
        "levels": [100.0, 250.0, 500.0],
        "level_desc": "длина пропуска",
    },
    "a5": {
        "label": "Квантование",
        "unit": "бит",
        "levels": [10.0, 8.0, 6.0],
        "level_desc": "разрядность АЦП",
    },
}

TARGETED_SETS: dict[str, tuple[str, ...]] = {
    "c3c4cz": ("C3", "Cz", "C4"),
    "motor_strip": ("C3", "Cz", "C4", "FC1", "FC2", "CP3", "CPz", "CP4"),
}

ABSTAIN_TAUS = tuple(round(t, 2) for t in np.arange(0.30, 0.951, 0.05))


@dataclass(frozen=True, slots=True)
class SubjectData:
    """Данные одного испытуемого для свипа (чистые массивы, без I/O)."""

    subject: str
    dataset: str
    x_train: np.ndarray  # (n_train, n_ch, n_times)
    y_train: np.ndarray
    x_test: np.ndarray  # (n_test, n_ch, n_times)
    y_test: np.ndarray
    ch_names: tuple[str, ...]
    sfreq: float


@dataclass(frozen=True, slots=True)
class RunResult:
    """Результат одной ячейки сетки: декодер × ось × уровень × испытуемый."""

    subject: str
    decoder: str
    axis: str
    level: float
    metrics: dict[str, float | int]
    abstain_points: list[dict[str, float]]
    working_point: dict[str, float] | None


def degradation_seed(base_seed: int, subject: str, axis: str, level: float) -> int:
    """Детерминированный seed ячейки: hash(base, subject, axis, level) — ТЗ §2.2."""
    payload = f"{base_seed}|{subject}|{axis}|{level}".encode()
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big") % (2**32)


def apply_degradation(
    x: np.ndarray,
    axis: str,
    level: float,
    ch_names: tuple[str, ...],
    sfreq: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """Применить одну деградацию по оси и уровню. Чистая функция.

    A2 уровень — доля случайных каналов (10/25/50%); A3 — α·σ дрейфа
    (наводка добавляется с амплитудой α/2·σ); A4 — длина пакета, gap_rate=10%;
    A5 — разрядность АЦП.
    """
    if axis == "a1":
        return noise_mod.add_white_noise(x, level, rng, sfreq=sfreq)
    if axis in ("a2", "a2i"):
        # a2 — обнуление (режим «нет восстановления»); a2i — то же обнуление,
        # но дропнутые каналы восстанавливаются интерполяцией от 3 ближайших
        # соседей (контрольное условие ТЗ: «с интерполяцией — как улучшение»)
        out, dropped = channels_mod.drop_random(x, ch_names, level / 100.0, rng)
        if axis == "a2i":
            out = channels_mod.interpolate_dropped(out, ch_names, dropped)
        return out
    if axis == "a3":
        drifted = drift_mod.add_baseline_drift(x, level, rng, sfreq=sfreq)
        return drift_mod.add_line_noise(drifted, sfreq, amp=level / 2.0, harmonics=(3,), rng=rng)
    if axis == "a4":
        # 3 пакета длиной gap_ms: доля порчи растёт с длиной пакета (0.4–2 с суммарно)
        return temporal_mod.apply_packet_loss(x, sfreq, gap_ms=level, mode="zoh", rng=rng, n_gaps=3)
    if axis == "a5":
        return quantization_mod.quantize(x, int(level))
    raise ValueError(f"неизвестная ось {axis!r}")


def run_cell(
    data: SubjectData,
    decoder_name: str,
    axis: str,
    level: float | None,
    base_seed: int,
    bootstrap_n: int = 1000,
) -> RunResult:
    """Одна ячейка сетки: fit на чистом train, predict на деградированном test.

    level=None — baseline (без деградации).
    """
    model = make_decoder(decoder_name)
    model.fit(data.x_train, data.y_train)
    if axis != "baseline" and level is not None:
        rng = np.random.default_rng(degradation_seed(base_seed, data.subject, axis, level))
        x_test_deg = apply_degradation(data.x_test, axis, level, data.ch_names, data.sfreq, rng)
    else:
        x_test_deg = data.x_test

    probs = model.predict_proba(x_test_deg)
    y_pred = np.asarray(np.argmax(probs, axis=1))
    metrics = metrics_with_ci(data.y_test, y_pred, n_bootstrap=bootstrap_n, seed=base_seed)

    points = abstain_mod.coverage_risk(probs, data.y_test, ABSTAIN_TAUS)
    wp = abstain_mod.working_point(points, max_risk=0.05)
    return RunResult(
        subject=data.subject,
        decoder=decoder_name,
        axis=axis,
        level=-1.0 if level is None else float(level),
        metrics=metrics,
        abstain_points=points,
        working_point=wp,
    )


def iter_sweep(
    subjects: list[SubjectData],
    decoders: list[str],
    axes: list[str],
    levels_by_axis: dict[str, list[float]],
    base_seed: int = 42,
    bootstrap_n: int = 1000,
) -> Iterator[RunResult]:
    """Генератор результатов свипа: baseline + все оси × уровни × декодеры × испытуемые."""
    for data in subjects:
        for decoder in decoders:
            # baseline
            yield run_cell(data, decoder, "baseline", None, base_seed, bootstrap_n)
            for axis in axes:
                for level in levels_by_axis.get(axis, []):
                    yield run_cell(data, decoder, axis, level, base_seed, bootstrap_n)


def failure_point(
    curves: dict[str, list[tuple[float, float]]],
    baseline_acc: dict[str, float],
    delta_pp: float = 15.0,
    kappa_min: float = 0.2,
) -> dict[str, float | None] | None:
    """Точка отказа: минимальный уровень, где медиана accuracy < baseline − delta_pp
    или медиана kappa < kappa_min (ТЗ §2.4 п.2). Формула — дословно в отчёт.

    curves: {decoder: [(level, median_accuracy), ...]} по возрастанию уровня;
    baseline_acc: {decoder: baseline_median_accuracy}.
    Возвращает {decoder: level | None} — уровень отказа или None, если падения нет.
    """
    out: dict[str, float | None] = {}
    for decoder, pts in curves.items():
        base = baseline_acc.get(decoder)
        if base is None:
            out[decoder] = None
            continue
        found: float | None = None
        for level, acc in pts:
            if acc < base - delta_pp / 100.0 or acc < kappa_min:
                found = float(level)
                break
        out[decoder] = found
    return out


def channel_importance(
    model: Any,
    x: np.ndarray,
    y: np.ndarray,
    ch_names: tuple[str, ...],
    sfreq: float,
    base_seed: int = 42,
) -> dict[str, Any]:
    """Важность каналов: поочерёдное обнуление → падение accuracy (ТЗ §2.4 п.3).

    Возвращает {ch: drop_pp} + агрегаты по группам (C3/Cz/C4 и все C*).
    Не гоняет полный свип — одна обученная модель, n_ch прогонов predict.
    """
    from degradation.core.metrics import accuracy as acc_fn

    base_acc = acc_fn(y, np.asarray(model.predict(x)))
    drops: dict[str, float] = {}
    for i, ch in enumerate(ch_names):
        x_mod = x.copy()
        x_mod[:, i, :] = 0.0
        a = acc_fn(y, np.asarray(model.predict(x_mod)))
        drops[ch] = round((base_acc - a) * 100.0, 4)
    groups: dict[str, float] = {}
    motor = [c for c in ("C3", "Cz", "C4") if c in drops]
    if motor:
        groups["C3+Cz+C4"] = round(float(np.mean([drops[c] for c in motor])), 4)
    c_all = [c for c in drops if c.upper().startswith("C") and len(c) <= 3]
    if c_all:
        groups["all_C"] = round(float(np.mean([drops[c] for c in c_all])), 4)
    top5 = sorted(drops.items(), key=lambda kv: -kv[1])[:5]
    return {
        "baseline_accuracy": round(base_acc, 6),
        "drops_pp": drops,
        "groups": groups,
        "top5": [{"channel": c, "drop_pp": v} for c, v in top5],
    }


def targeted_channel_drop(
    model: Any,
    x: np.ndarray,
    y: np.ndarray,
    ch_names: tuple[str, ...],
    targets: tuple[str, ...],
) -> float:
    """Accuracy при обнулении заданной группы каналов (для Э4/сравнения)."""
    from degradation.core.metrics import accuracy as acc_fn

    idx = [ch_names.index(t) for t in targets if t in ch_names]
    x_mod = x.copy()
    if idx:
        x_mod[:, idx, :] = 0.0
    return acc_fn(y, np.asarray(model.predict(x_mod)))


def config_hash(config: dict[str, Any]) -> str:
    """Короткий хэш конфига для run_id (ADR-0002)."""
    payload = str(sorted((k, str(v)) for k, v in config.items())).encode()
    return hashlib.sha256(payload).hexdigest()[:8]


__all__ = [
    "AXES",
    "ABSTAIN_TAUS",
    "TARGETED_SETS",
    "SubjectData",
    "RunResult",
    "degradation_seed",
    "apply_degradation",
    "run_cell",
    "iter_sweep",
    "failure_point",
    "channel_importance",
    "targeted_channel_drop",
    "config_hash",
    "Callable",
]
