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
from degradation.core.sweep import degradation_seed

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
    # деградация A1 на уровне 0 дБ с детерминированным seed
    from degradation.core.sweep import apply_degradation

    rng = np.random.default_rng(degradation_seed(SEED, SUBJECT, "a1", 0.0))
    x_deg = apply_degradation(x_te, "a1", 0.0, tuple(str(c) for c in data["ch_names"]), 250.0, rng)
    pred_deg = np.asarray(model.predict(x_deg))
    m_deg = metrics_with_ci(y_te, pred_deg, n_bootstrap=200, seed=SEED)
    return {
        "baseline": m,
        "a1_0db": m_deg,
    }


@pytest.mark.skipif(not HAS_CACHE, reason="кэш данных не построен")
def test_baseline_golden(pytestconfig: pytest.Config) -> None:
    result = _compute()
    if pytestconfig.getoption("--update-golden"):
        GOLDEN_PATH.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
        pytest.skip("golden обновлён")
    assert GOLDEN_PATH.exists(), "golden-файл отсутствует; запустите just golden-update"
    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    for key in ("baseline", "a1_0db"):
        for metric, value in golden[key].items():
            assert abs(float(result[key][metric]) - float(value)) <= 1e-6, (
                f"{key}.{metric}: golden {value} != получено {result[key][metric]}"
            )
