"""Тест контракта кэша эпох (план T1.2): размерности, классы, отсутствие executed-ранов.

Требует существующего кэша (just data); в CI пропускается, если data/ нет —
см. skipif ниже. Ветка (в) — главный тест: в EEGMMIDB не должно быть ранов
с executed-движением (ranы 3/7/11 исключены при подготовке).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

CACHE = Path(__file__).resolve().parents[3].parent / "data" / "cache" / "epochs"
HAS_CACHE = (CACHE / "bnci2014_001").exists()


@pytest.mark.skipif(not HAS_CACHE, reason="кэш эпох не построен (just data)")
class TestBnciContract:
    def test_shapes_and_types(self) -> None:
        for npz in sorted((CACHE / "bnci2014_001").glob("*.npz")):
            data = np.load(npz, allow_pickle=True)
            x_tr, x_te = data["x_train"], data["x_test"]
            assert x_tr.ndim == 3 and x_te.ndim == 3, f"{npz.name}: ожидались 3D эпохи"
            assert x_tr.shape[1] == 22, f"{npz.name}: 22 EEG-канала, получено {x_tr.shape[1]}"
            assert x_tr.shape[2] == 750, f"{npz.name}: 3 с × 250 Гц = 750 отсчётов"
            assert np.isfinite(x_tr).all() and np.isfinite(x_te).all()
            assert data["ch_names"].shape == (22,)
            assert float(data["sfreq"]) == 250.0

    def test_classes_exactly_0123(self) -> None:
        for npz in sorted((CACHE / "bnci2014_001").glob("*.npz")):
            data = np.load(npz, allow_pickle=True)
            for key in ("y_train", "y_test"):
                y = data[key]
                assert set(np.unique(y).tolist()) == {0, 1, 2, 3}, (
                    f"{npz.name}/{key}: классы {np.unique(y)}, ожидались ровно 0..3"
                )

    def test_balanced_trials(self) -> None:
        for npz in sorted((CACHE / "bnci2014_001").glob("*.npz")):
            data = np.load(npz, allow_pickle=True)
            counts = np.bincount(data["y_train"].astype(int))
            assert len(counts) == 4, f"{npz.name}: {counts}"
            assert counts.max() - counts.min() <= 12, f"{npz.name}: дисбаланс {counts}"


@pytest.mark.skipif(
    not (CACHE / "physionet").exists(), reason="кэш physionet не построен (just data)"
)
class TestPhysionetContract:
    def test_shapes(self) -> None:
        for npz in sorted((CACHE / "physionet").glob("*.npz")):
            data = np.load(npz, allow_pickle=True)
            x_tr = data["x_train"]
            assert x_tr.ndim == 3
            assert x_tr.shape[1] == 64, f"{npz.name}: 64 канала, получено {x_tr.shape[1]}"
            assert x_tr.shape[2] == 750

    def test_no_executed_runs(self) -> None:
        """Главный тест T1.2(в): imagined-раны только 4/8/12 — executed (3/7/11) исключены.

        Проверяем по манифесту: imagined_runs строго [4, 8, 12], и метки —
        только 2 класса (левая/правая кисть), 4 классов быть не может.
        """
        import json

        manifest_path = CACHE / "manifest.json"
        assert manifest_path.exists(), "манифест кэша не найден"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["imagined_runs"] == [4, 8, 12], (
            f"в манифесте executed-раны: {manifest['imagined_runs']}"
        )
        for npz in sorted((CACHE / "physionet").glob("*.npz")):
            data = np.load(npz, allow_pickle=True)
            y = np.concatenate([data["y_train"], data["y_test"]])
            assert set(np.unique(y).tolist()) <= {0, 1}, (
                f"{npz.name}: executed-раны дают >2 классов: {np.unique(y)}"
            )
