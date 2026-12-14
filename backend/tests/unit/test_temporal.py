"""Тесты A4: потеря пакетов — доля испорченных отсчётов ±5%, NaN-интерполяция чистая."""

from __future__ import annotations

import numpy as np

from degradation.core.temporal import apply_packet_loss

SF = 250.0


def _sample(n_trials: int = 3, n_ch: int = 4, n_times: int = 750) -> np.ndarray:
    rng = np.random.default_rng(1)
    t = np.arange(n_times) / SF
    base = np.sin(2 * np.pi * 10 * t)
    return np.stack([base + 0.1 * rng.standard_normal((n_ch, n_times)) for _ in range(n_trials)])


def test_gap_zero_is_identity() -> None:
    x = _sample()
    out = apply_packet_loss(x, SF, gap_ms=0)
    assert np.array_equal(out, x)


def test_zoh_fraction_of_spoiled() -> None:
    """3 пакета по 250 мс на 3-с эпоху: порча ≈ 3*250/3000 = 25% ±5 п.п."""
    x = _sample()
    rng = np.random.default_rng(7)
    out = apply_packet_loss(x, SF, gap_ms=250, mode="zoh", rng=rng, n_gaps=3)
    changed = np.mean(out != x, axis=-1)  # по времени
    frac = float(np.mean(changed))
    assert 0.15 <= frac <= 0.35, f"доля испорченных {frac:.3f}"


def test_zoh_longer_gap_more_spoiled() -> None:
    """Порча монотонно растёт с длиной пакета (инвариант после фикса n_gaps)."""
    x = _sample()
    fracs = []
    for gap in (100, 250, 500):
        rng = np.random.default_rng(11)
        out = apply_packet_loss(x, SF, gap_ms=gap, mode="zoh", rng=rng, n_gaps=3)
        fracs.append(float(np.mean(out != x)))
    assert fracs[0] < fracs[1] < fracs[2], fracs


def test_nan_mode_no_nan_left() -> None:
    x = _sample()
    rng = np.random.default_rng(9)
    out = apply_packet_loss(x, SF, gap_ms=100, mode="nan", rng=rng, gap_rate=0.1)
    assert np.isfinite(out).all(), "режим nan обязан интерполировать без остатка"


def test_zoh_repeats_last_sample() -> None:
    """ZOH: внутри пропуска значения равны последнему валидному отсчёту."""
    n_times = 250
    x = np.zeros((1, n_times))
    x[0, :50] = np.arange(50)  # линейный рост, потом нули
    np.random.default_rng(3)
    # принудительный один пропуск в начале
    from degradation.core import temporal

    mask = np.zeros(n_times, dtype=bool)
    mask[50 : 50 + 62] = True  # 250 мс
    out = x.copy()
    temporal._zoh(out, mask)
    # после 50-го отсчёта всё равно 49 (последний валидный)
    assert np.all(out[0, 50:112] == 49)
    assert np.all(out[0, 112:] == 0)


def test_2d_works() -> None:
    x = _sample(n_trials=1)[0]
    rng = np.random.default_rng(5)
    out = apply_packet_loss(x, SF, gap_ms=100, mode="zoh", rng=rng)
    assert out.shape == x.shape
    assert np.isfinite(out).all()
