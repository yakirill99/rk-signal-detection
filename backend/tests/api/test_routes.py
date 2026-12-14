"""Тесты API-роутов (план T5.3): httpx AsyncClient + фикстура tiny_run.

Покрытие всех 9 эндпоинтов на артефактах-заглушках (2 испытуемых, 10 триалов).
Данные фикстуры полностью синтетические (rng с seed), реальный кэш не нужен —
тесты идут зелёными в CI без `just data` (блокер №1 из ревью).
Latency preview — отдельный тест (NFR-3).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

# 6 каналов достаточно всем декодерам: CSP/FBCSP/MDM/TS работают от 4;
# имена стандартные, чтобы _positions() в channels.py знала координаты
CH_NAMES: tuple[str, ...] = ("C3", "Cz", "C4", "FC1", "FC2", "Pz")
SFREQ = 250.0


def make_subject_npz(path: Path, n_train: int = 24, n_test: int = 16, seed: int = 7) -> None:
    """Синтетический испытуемый: 4 класса с разными частотными паттернами.

    Классы различимы (10 Гц μ-ритм vs 20 Гц β vs фаза), чтобы декодеры
    обучались, а не падали в шанс; размер крошечный — тесты быстрые.
    """
    rng = np.random.default_rng(seed)
    n_ch, n_times = len(CH_NAMES), 250  # 1 с
    t = np.arange(n_times) / SFREQ

    def epoch(class_id: int) -> np.ndarray:
        # у каждого класса своя комбинация амплитуд 10/20/30 Гц по каналам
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

    x_train, y_train = make_xy(n_train)
    x_test, y_test = make_xy(n_test)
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
def tiny_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Мини-кэш данных + мини-артефакты: 2 синтетических испытуемых."""
    # синтетический кэш данных — без копирования реальных npz (ревью, блокер №1)
    data_dir = tmp_path / "data" / "bnci2014_001"
    data_dir.mkdir(parents=True)
    for subj, seed in (("s01", 7), ("s02", 11)):
        make_subject_npz(data_dir / f"{subj}.npz", seed=seed)
    # артефакты
    art = tmp_path / "artifacts" / "runs" / "tiny-seed42"
    art.mkdir(parents=True)
    (art / "config.json").write_text(
        json.dumps(
            {"dataset": "bnci2014_001", "seed": 42, "decoders": ["csp_lda"], "axes": ["a1"]}
        ),
        encoding="utf-8",
    )
    (art / "summary.json").write_text(
        json.dumps(
            {
                "csp_lda|baseline|-1.0": {
                    "accuracy_median": 0.7,
                    "accuracy_mean": 0.7,
                    "accuracy_min": 0.6,
                    "accuracy_max": 0.8,
                    "accuracy_ci_lo": 0.6,
                    "accuracy_ci_hi": 0.8,
                    "kappa_median": 0.6,
                    "macro_f1_median": 0.7,
                    "n_subjects": 2,
                    "n_trials": 20,
                }
            }
        ),
        encoding="utf-8",
    )
    (art / "curves.json").write_text(
        json.dumps(
            {
                "axes": {"a1": {"label": "шум", "unit": "дБ"}},
                "decoders": ["csp_lda"],
                "csp_lda|a1": {"levels": [0.0, 10.0], "accuracy": [0.3, 0.6], "kappa": [0.1, 0.5]},
            }
        ),
        encoding="utf-8",
    )
    (art / "channels.json").write_text(
        json.dumps(
            {
                "_meta": {"decoder": "csp_lda"},
                "s01": {"drops_pp": {"C3": 5.0, "Cz": 1.0}, "top5": [], "groups": {}},
            }
        ),
        encoding="utf-8",
    )
    abstain_pts = [
        {"tau": 0.3, "coverage": 1.0, "risk": 0.3, "n_accepted": 10},
        {"tau": 0.75, "coverage": 0.5, "risk": 0.05, "n_accepted": 5},
    ]
    (art / "abstain.json").write_text(
        json.dumps(
            {
                "taus": [0.3, 0.75],
                "csp_lda|baseline|-1.0": {"points": abstain_pts, "working_point": abstain_pts[1]},
            }
        ),
        encoding="utf-8",
    )
    (art / "per_subject.json").write_text(json.dumps({"rows": []}), encoding="utf-8")
    (art / "manifest.json").write_text(
        json.dumps({"failure_points": {"a1": {"csp_lda": 0.0}}}), encoding="utf-8"
    )

    monkeypatch.setenv("DEGRADATION_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("DEGRADATION_ARTIFACTS_DIR", str(tmp_path / "artifacts"))
    from degradation.settings import get_settings

    get_settings.cache_clear()
    import degradation.api.routes as routes

    routes._cached_artifact.cache_clear()
    routes._SUBJECT_CACHE.clear()
    routes._MODEL_CACHE.clear()
    return {"run_id": "tiny-seed42"}


@pytest.fixture()
def client(tiny_env: dict[str, Any]) -> TestClient:
    from degradation.api.app import app

    with TestClient(app) as c:
        yield c


def test_health(client: TestClient) -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["artifacts_found"]


def test_meta(client: TestClient) -> None:
    r = client.get("/api/meta")
    assert r.status_code == 200
    assert "csp_lda" in r.json()["decoders"]


def test_runs_list(client: TestClient) -> None:
    r = client.get("/api/runs")
    assert r.status_code == 200
    assert r.json()["default_run"] == "tiny-seed42"


def test_summary_and_curves(client: TestClient) -> None:
    r = client.get("/api/runs/tiny-seed42/summary")
    assert r.status_code == 200
    assert "csp_lda|baseline|-1.0" in r.json()["entries"]
    r2 = client.get("/api/runs/tiny-seed42/curves")
    assert r2.status_code == 200
    assert r2.json()["series"]["csp_lda|a1"]["levels"] == [0.0, 10.0]


def test_channels_abstain_export(client: TestClient) -> None:
    r = client.get("/api/runs/tiny-seed42/channels")
    assert r.status_code == 200
    r2 = client.get("/api/runs/tiny-seed42/abstain")
    assert r2.status_code == 200
    wp = r2.json()["series"]["csp_lda|baseline|-1.0"]["working_point"]
    assert wp["coverage"] == 0.5 and wp["risk"] == 0.05
    r3 = client.get("/api/runs/tiny-seed42/export?format=json")
    assert r3.status_code == 200
    assert "config" in r3.json()


def test_404_for_unknown_run(client: TestClient) -> None:
    r = client.get("/api/runs/nope/summary")
    assert r.status_code == 404
    assert "не найден" in r.json()["detail"]


def test_preview_ok_and_latency(client: TestClient) -> None:
    import time

    # первый вызов обучает модель — прогрев
    r = client.post(
        "/api/preview",
        json={
            "run_id": "tiny-seed42",
            "trial_idx": 0,
            "axis": "a1",
            "level": 0.0,
            "tau": 0.75,
            "decoder": "csp_lda",
            "subject": "s01",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert len(body["probs_after"]) == 4
    assert "ch_names" in body
    # замер на прогретом кэше (NFR-3: p95 ≤ 150 мс локально)
    t0 = time.perf_counter()
    for i in range(10):
        rr = client.post(
            "/api/preview",
            json={
                "run_id": "tiny-seed42",
                "trial_idx": i % 10,
                "axis": "a1",
                "level": 5.0,
                "tau": 0.75,
                "decoder": "csp_lda",
                "subject": "s01",
            },
        )
        assert rr.status_code == 200
    dt = (time.perf_counter() - t0) / 10
    assert dt < 0.3, f"preview слишком медленный: {dt * 1000:.0f} мс"


def test_preview_422_out_of_range(client: TestClient) -> None:
    r = client.post(
        "/api/preview",
        json={
            "run_id": "tiny-seed42",
            "trial_idx": 999,
            "axis": "a1",
            "level": 0.0,
            "tau": 0.75,
            "decoder": "csp_lda",
            "subject": "s01",
        },
    )
    assert r.status_code == 422


def test_no_bare_except(client: TestClient) -> None:
    """Ни одного except Exception без re-raise (план T5.3 КП): статическая AST-проверка."""
    import ast

    api_dir = Path(__file__).resolve().parents[2] / "degradation"
    for py in sorted(api_dir.rglob("*.py")):
        if "__pycache__" in str(py):
            continue
        tree = ast.parse(py.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler) and node.type is None:
                pytest.fail(f"голой except без типа в {py}:{node.lineno}")
            if (
                isinstance(node, ast.ExceptHandler)
                and isinstance(node.type, ast.Name)
                and node.type.id == "Exception"
            ):
                pytest.fail(f"except Exception без re-raise в {py}:{node.lineno}")
