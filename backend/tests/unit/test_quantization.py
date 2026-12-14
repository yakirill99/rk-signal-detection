"""Тесты A5: квантование — уникальных значений ≤ 2^bits, 16 бит почти идентично."""

from __future__ import annotations

import numpy as np

from degradation.core.quantization import quantize


def test_unique_values_bounded() -> None:
    rng = np.random.default_rng(0)
    x = rng.standard_normal((3, 500))
    for bits in (6, 8, 10):
        q = quantize(x, bits)
        uniq = [len(np.unique(q[i])) for i in range(q.shape[0])]
        assert all(u <= 2**bits for u in uniq), f"bits={bits}: {uniq}"


def test_16bits_near_identical() -> None:
    rng = np.random.default_rng(1)
    x = rng.standard_normal((2, 750))
    q = quantize(x, 16)
    err = np.max(np.abs(q - x)) / (np.max(np.abs(x)) + 1e-12)
    assert err < 1e-3


def test_shape_preserved_and_finite() -> None:
    rng = np.random.default_rng(2)
    x3 = rng.standard_normal((2, 3, 100))
    q = quantize(x3, 8)
    assert q.shape == x3.shape
    assert np.isfinite(q).all()
