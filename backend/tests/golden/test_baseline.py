"""Golden-тест baseline (план T3.4): метрики на фикс. подмножестве должны совпадать до 1e-6.

Требует кэша данных (skipif). Обновление: just golden-update
(pytest tests/golden --update-golden).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from degradation.core.decoders import make_decoder
from degradation.core.metrics import metrics_with_ci
from degradation.core.sweep import apply_degradation, degradation_seed

GOLDEN_DIR = Path(__file__).parent
GOLDEN_PATH = GOLDEN_DIR / "metrics_seed42.json"
# data/ живёт рядом с репозиторием: repo/backend/tests/golden → parents[3] = repo, /.. → my-project
CACHE = Path(__file__).resolve().parents[3].parent / "data" / "cache" / "epochs" / "bnci2014_001"
HAS_CACHE = CACHE.exists()

SUBJECT = "s01"
DECODER = "csp_lda"
SEED = 42


def _compute() -> dict[str, object]:
    data = np.load(CACHE / f"{SUBJECT}.npz", allow_pickle=True)
    x_tr, y_tr = data["x_train"], data["y_train"]
    x_te, y_te = data["x_test"], data["y_test"]
    model = make_decoder(DECODER)
    model.fit(x_tr, y_tr)
    pred = np.asarray(model.predict(x_te))
    m = metrics_with_ci(y_te, pred, n_bootstrap=200, seed=SEED)

    def degraded(axis: str, level: float) -> dict[str, float | int]:
        """Метрики на деградированном тесте с детерминированным seed."""
        rng = np.random.default_rng(degradation_seed(SEED, SUBJECT, axis, level))
        x_deg = apply_degradation(
            x_te, axis, level, tuple(str(c) for c in data["ch_names"]), 250.0, rng
        )
        return metrics_with_ci(y_te, np.asarray(model.predict(x_deg)), n_bootstrap=200, seed=SEED)

    # два уровня A1: −5 дБ — плавная деградация (контроль чувствительности),
    # 0 дБ — коллапс (контроль краевого случая); ревью, вопрос 3:
    # golden не должен фиксировать только полный коллапс
    return {
        "baseline": m,
        "a1_-5db": degraded("a1", -5.0),
        "a1_0db": degraded("a1", 0.0),
    }


@pytest.mark.skipif(not HAS_CACHE, reason="кэш данных не построен")
def test_baseline_golden(pytestconfig: pytest.Config) -> None:
    result = _compute()
    if pytestconfig.getoption("--update-golden"):
        GOLDEN_PATH.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
        pytest.skip("golden обновлён")
    assert GOLDEN_PATH.exists(), "golden-файл отсутствует; запустите just golden-update"
    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    for key in ("baseline", "a1_-5db", "a1_0db"):
        for metric, value in golden[key].items():
            assert abs(float(result[key][metric]) - float(value)) <= 1e-6, (
                f"{key}.{metric}: golden {value} != получено {result[key][metric]}"
            )
