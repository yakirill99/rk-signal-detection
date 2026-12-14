"""Тесты A2: выпадение каналов — нули, идентичность при frac=0, интерполяция без NaN."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.extra import numpy as hnp

from degradation.core.channels import drop_random, drop_targeted, interpolate_dropped

CH = ("Fz", "FC3", "FC1", "C3", "Cz", "C4", "CP3", "CPz")


def _sample(n_trials: int = 5) -> np.ndarray:
    rng = np.random.default_rng(0)
    return rng.standard_normal((n_trials, len(CH), 250))


@settings(max_examples=30, deadline=None)
@given(frac=st.floats(min_value=0.0, max_value=0.9, allow_nan=False))
def test_dropped_channels_are_zero(frac: float) -> None:
    x = _sample()
    rng = np.random.default_rng(42)
    out, dropped = drop_random(x, CH, frac, rng)
    assert out.shape == x.shape
    if dropped:
        idx = [CH.index(d) for d in dropped]
        assert np.all(out[:, idx, :] == 0), "дропнутый канал должен быть строго нулевым"


def test_frac_zero_identity() -> None:
    x = _sample()
    rng = np.random.default_rng(42)
    out, dropped = drop_random(x, CH, 0.0, rng)
    assert dropped == ()
    assert np.array_equal(out, x)


def test_targeted_drop() -> None:
    x = _sample()
    out, dropped = drop_targeted(x, CH, ("C3", "Cz", "NOPE"))
    assert set(dropped) == {"C3", "Cz"}
    i3, iz = CH.index("C3"), CH.index("Cz")
    assert np.all(out[:, i3, :] == 0) and np.all(out[:, iz, :] == 0)
    # остальные каналы не тронуты
    others = [i for i in range(len(CH)) if i not in (i3, iz)]
    assert np.array_equal(out[:, others, :], x[:, others, :])


def test_interpolate_no_nan() -> None:
    x = _sample()
    out, dropped = drop_targeted(x, CH, ("C3", "C4"))
    interp = interpolate_dropped(out, CH, dropped)
    assert np.isfinite(interp).all()
    i3 = CH.index("C3")
    # интерполированный канал больше не нулевой (соседи есть)
    assert np.abs(interp[:, i3, :]).sum() > 0


def test_2d_drop() -> None:
    rng = np.random.default_rng(5)
    x2 = rng.standard_normal((len(CH), 250))
    rng2 = np.random.default_rng(6)
    out, dropped = drop_random(x2, CH, 0.5, rng2)
    assert out.shape == x2.shape
    if dropped:
        idx = [CH.index(d) for d in dropped]
        assert np.all(out[idx, :] == 0)


@settings(max_examples=15, deadline=None)
@given(x=hnp.arrays(np.float64, (2, 6, 100), elements=st.floats(-10, 10)))
def test_drop_random_never_nan(x: np.ndarray) -> None:
    names = tuple(f"ch{i}" for i in range(6))
    rng = np.random.default_rng(0)
    out, _ = drop_random(x, names, 0.5, rng)
    assert np.isfinite(out).all()
