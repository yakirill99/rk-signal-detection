"""Интеграционный тест свипа (ревью, блокер №1): sweep/__main__.py — не 0 %.

Гоняет полный путь `main()` на синтетическом кэше (2 испытуемых × 6 каналов):
load_all_subjects → iter_sweep → артефакты. Без реального датасета — работает в CI.
Ловит деградацию связки «конфиг → данные → артефакты», которую не видят юнит-тесты.
"""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

CH_NAMES: tuple[str, ...] = ("C3", "Cz", "C4", "FC1", "FC2", "Pz")
SFREQ = 250.0


def _make_subject_npz(path: Path, seed: int) -> None:
    """Синтетический испытуемый (как в tests/api/test_routes.py)."""
    rng = np.random.default_rng(seed)
    n_ch, n_times = len(CH_NAMES), 250
    t = np.arange(n_times) / SFREQ

    def epoch(class_id: int) -> np.ndarray:
        x = np.zeros((n_ch, n_times))
        for ch in range(n_ch):
            f1 = 10.0 + 2.0 * class_id
            a1 = 1.0 + 0.3 * ((ch + class_id) % 4)
            x[ch] = a1 * np.sin(2 * np.pi * f1 * t + 0.5 * ch)
            x[ch] += 0.5 * np.sin(2 * np.pi * 22.0 * t + class_id)
        return x + rng.normal(0, 0.3, x.shape)

    def make_xy(n: int) -> tuple[np.ndarray, np.ndarray]:
        y = rng.integers(0, 4, size=n)
        return np.stack([epoch(int(c)) for c in y]), y

    x_train, y_train = make_xy(24)
    x_test, y_test = make_xy(16)
    np.savez_compressed(
        path,
        x_train=x_train,
        y_train=y_train,
        x_test=x_test,
        y_test=y_test,
        ch_names=np.array(CH_NAMES),
        sfreq=np.array(SFREQ),
    )


@pytest.fixture()
def sweep_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Синтетический кэш + конфиг: одна ось, один декодер — секунды, не минуты."""
    data_dir = tmp_path / "data" / "bnci2014_001"
    data_dir.mkdir(parents=True)
    for subj, seed in (("s01", 7), ("s02", 11)):
        _make_subject_npz(data_dir / f"{subj}.npz", seed)

    cfg = tmp_path / "tiny.yaml"
    cfg.write_text(
        "dataset: bnci2014_001\n"
        "decoders: [csp_lda]\n"
        "axes: [a1, a2]\n"
        "levels:\n"
        "  a1: [0.0, 10.0]\n"
        "  a2: [10.0]\n"
        "seed: 42\n"
        "bootstrap_n: 50\n"
        "max_subjects: 2\n"
        "run_id: tiny-ci\n",
        encoding="utf-8",
    )
    out_dir = tmp_path / "artifacts"
    monkeypatch.setenv("DEGRADATION_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("DEGRADATION_ARTIFACTS_DIR", str(out_dir))
    # get_settings — lru_cache: сбрасываем, чтобы env подействовал
    from degradation.settings import get_settings

    get_settings.cache_clear()
    return {"config": cfg, "artifacts": out_dir / "runs" / "tiny-ci"}


def test_sweep_main_end_to_end(sweep_env: dict[str, Any]) -> None:
    """Полный прогон main(): артефакты записаны и согласованы между собой."""
    sweep = importlib.import_module("degradation.sweep.__main__")

    rc = sweep.main(["--config", str(sweep_env["config"])])
    assert rc == 0

    out: Path = sweep_env["artifacts"]
    for name in ("config", "summary", "per_subject", "curves", "channels", "abstain", "manifest"):
        assert (out / f"{name}.json").exists(), f"нет артефакта {name}.json"

    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    # baseline + a1×2 + a2×1 = 4 ячейки на испытуемого × 2
    assert "csp_lda|baseline|-1.0" in summary
    assert "csp_lda|a1|0.0" in summary
    assert summary["csp_lda|baseline|-1.0"]["n_subjects"] == 2

    curves = json.loads((out / "curves.json").read_text(encoding="utf-8"))
    # кривые по-субъектно: 2 испытуемых × 2 уровня = 4 точки, уровни {0, 10}
    assert sorted(set(curves["csp_lda|a1"]["levels"])) == [0.0, 10.0]
    assert len(curves["csp_lda|a1"]["levels"]) == 4

    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["n_cells"] == 8  # 2 subj × (1 baseline + 2 a1 + 1 a2)
    assert manifest["failure_points"], "точки отказа пусты"


def test_sweep_main_data_dir_from_settings(
    sweep_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """DATA_DIR для свипа берётся из Settings (env-переменные работают)."""
    from degradation.settings import Settings

    s = Settings()
    assert str(s.artifacts_dir).endswith("artifacts")
    # данные свипа — из env (фикстура выставила), а не из захардкоженного пути
    assert "data" in str(s.data_dir)
