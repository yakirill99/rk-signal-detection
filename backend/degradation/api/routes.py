"""Роуты API: только чтение артефактов + живой preview (ТЗ §5, план T5.1–T5.4).

Чтение — с диска через lru_cache; preview — LRU-кэш моделей/сигналов,
деградация и предсказание на numpy, без fit в запросе (NFR-3).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import APIRouter, HTTPException, Query

from degradation.api.errors import ArtifactsMissing, BadRequest, NotFound
from degradation.api.schemas import (
    Abstain,
    AbstainSeries,
    ChannelImportance,
    Curves,
    Health,
    Meta,
    PreviewRequest,
    RunInfo,
    RunsList,
    Summary,
    SummaryEntry,
    TrialRow,
    TrialsPage,
)
from degradation.core.decoders import make_decoder
from degradation.core.sweep import AXES, apply_degradation, degradation_seed
from degradation.services.store import list_runs, read_artifact
from degradation.settings import get_settings

router = APIRouter(prefix="/api")


def _runs_dir() -> Path:
    return get_settings().artifacts_dir / "runs"


def _run_dir(run_id: str) -> Path:
    d = _runs_dir() / run_id
    if not d.exists():
        raise NotFound(
            f"прогон {run_id!r} не найден; доступные: {[r['id'] for r in list_runs(_runs_dir())]}"
        )
    return d


def _require_artifacts() -> None:
    if not _runs_dir().exists():
        raise ArtifactsMissing("каталог artifacts/runs/ не найден — запустите just run")


@router.get("/health", response_model=Health)
def health() -> Health:
    runs = list_runs(_runs_dir()) if _runs_dir().exists() else []
    from degradation import __version__

    return Health(
        status="ok",
        version=__version__,
        artifacts_found=bool(runs),
        n_runs=len(runs),
    )


@router.get("/meta", response_model=Meta)
def meta() -> Meta:
    import numpy
    import pyriemann
    import scipy
    import sklearn

    axes_meta = [
        {
            "id": ax,
            "label": m["label"],
            "unit": m["unit"],
            "levels": m["levels"],
            "level_desc": m["level_desc"],
        }
        for ax, m in AXES.items()
    ]
    return Meta(
        datasets=["bnci2014_001", "physionet"],
        decoders=["csp_lda", "fbcsp_svm", "mdm", "ts_lr"],
        axes=axes_meta,
        default_seed=get_settings().default_seed,
        versions={
            "numpy": numpy.__version__,
            "scipy": scipy.__version__,
            "sklearn": sklearn.__version__,
            "pyriemann": pyriemann.__version__,
        },
    )


@router.get("/runs", response_model=RunsList)
def runs() -> RunsList:
    _require_artifacts()
    items = [RunInfo(**r) for r in list_runs(_runs_dir())]
    default = next((i.id for i in items if i.has_summary), None)
    return RunsList(runs=items, default_run=default)


@lru_cache(maxsize=32)
def _cached_artifact(run_id: str, name: str) -> dict[str, Any]:
    return read_artifact(_run_dir(run_id), name)


@router.get("/runs/{run_id}/summary", response_model=Summary)
def run_summary(run_id: str) -> Summary:
    _require_artifacts()
    try:
        raw = _cached_artifact(run_id, "summary")
    except FileNotFoundError as e:
        raise NotFound(str(e)) from e
    manifest = _cached_artifact(run_id, "manifest")
    entries = {k: SummaryEntry(**v) for k, v in raw.items()}
    return Summary(
        run_id=run_id,
        entries=entries,
        failure_points=manifest.get("failure_points", {}),
    )


@router.get("/runs/{run_id}/curves", response_model=Curves)
def run_curves(run_id: str) -> Curves:
    _require_artifacts()
    try:
        raw = _cached_artifact(run_id, "curves")
    except FileNotFoundError as e:
        raise NotFound(str(e)) from e
    axes_out = {k: v for k, v in raw["axes"].items()}
    series = {k: v for k, v in raw.items() if k not in ("axes", "decoders")}
    return Curves(run_id=run_id, decoders=raw["decoders"], axes=axes_out, series=series)


@router.get("/runs/{run_id}/channels", response_model=ChannelImportance)
def run_channels(run_id: str) -> ChannelImportance:
    _require_artifacts()
    try:
        raw = _cached_artifact(run_id, "channels")
    except FileNotFoundError as e:
        raise NotFound(str(e)) from e
    meta = raw.get("_meta", {})
    per_subject = {k: v for k, v in raw.items() if k != "_meta"}
    # топ-5 по медиане важности по всем испытуемым
    drops: dict[str, list[float]] = {}
    for _subj, payload in per_subject.items():
        for ch, val in payload["drops_pp"].items():  # type: ignore[index]
            drops.setdefault(ch, []).append(float(val))
    med = {ch: float(np.median(v)) for ch, v in drops.items()}
    top5 = sorted(med.items(), key=lambda kv: -kv[1])[:5]
    return ChannelImportance(
        run_id=run_id,
        decoder=str(meta.get("decoder", "")),
        per_subject=per_subject,
        top5=[{"channel": c, "drop_pp": v} for c, v in top5],
    )


@router.get("/runs/{run_id}/abstain", response_model=Abstain)
def run_abstain(run_id: str) -> Abstain:
    _require_artifacts()
    try:
        raw = _cached_artifact(run_id, "abstain")
    except FileNotFoundError as e:
        raise NotFound(str(e)) from e
    taus = raw["taus"]
    series: dict[str, AbstainSeries] = {}
    for key, payload in raw.items():
        if key == "taus":
            continue
        series[key] = AbstainSeries(**payload)
    return Abstain(run_id=run_id, taus=taus, series=series)


@router.get("/runs/{run_id}/trials", response_model=TrialsPage)
def run_trials(
    run_id: str,
    subject: str = Query(description="испытуемый, например s01"),
    n: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    decoder: str = Query(default="csp_lda"),
) -> TrialsPage:
    """Список тестовых триалов: индексы, метки, предсказания обученной модели."""
    _require_artifacts()
    cfg = _cached_artifact(run_id, "config")
    data = _load_subject(str(cfg.get("dataset", "bnci2014_001")), subject)
    if data is None:
        raise NotFound(f"испытуемый {subject!r} не найден в кэше")
    x_test, y_test = data
    model, _ = _get_model(run_id, subject, decoder, str(cfg.get("dataset", "bnci2014_001")))
    probs = model.predict_proba(x_test)
    pred = np.argmax(probs, axis=1)
    total = len(y_test)
    lo, hi = offset, min(offset + n, total)
    rows = [
        TrialRow(
            trial_idx=i,
            y_true=int(y_test[i]),
            predicted=int(pred[i]),
            confidence=float(probs[i].max()),
        )
        for i in range(lo, hi)
    ]
    return TrialsPage(run_id=run_id, subject=subject, total=total, trials=rows)


@router.get("/runs/{run_id}/export")
def run_export(
    run_id: str, format: str = Query(default="json", pattern="^(csv|json)$")
) -> dict[str, Any]:
    """Экспорт прогона: конфиг + сводка одним файлом (FR-7.4)."""
    _require_artifacts()
    if format == "json":
        return {
            "config": _cached_artifact(run_id, "config"),
            "summary": _cached_artifact(run_id, "summary"),
        }
    # csv: плоская таблица decoder,axis,level,metric
    summary = _cached_artifact(run_id, "summary")
    rows = []
    for key, v in summary.items():
        decoder, axis, level = key.split("|")
        for metric, val in v.items():
            rows.append(
                {"decoder": decoder, "axis": axis, "level": level, "metric": metric, "value": val}
            )
    return {"format": "csv", "rows": rows}


# ---------------------------------------------------------------------------
# Preview: живой эндпоинт (T5.2)
# ---------------------------------------------------------------------------

_SUBJECT_CACHE: dict[tuple[str, str], tuple[np.ndarray, np.ndarray, tuple[str, ...], float]] = {}
_MODEL_CACHE: dict[tuple[str, str, str], Any] = {}


def _load_subject(dataset: str, subject: str) -> tuple[np.ndarray, np.ndarray] | None:
    key = (dataset, subject)
    if key not in _SUBJECT_CACHE:
        path = get_settings().data_dir / dataset / f"{subject}.npz"
        if not path.exists():
            return None
        data = np.load(path, allow_pickle=True)
        _SUBJECT_CACHE[key] = (
            data["x_test"].astype(np.float64),
            data["y_test"].astype(np.int64),
            tuple(str(c) for c in data["ch_names"].tolist()),
            float(data["sfreq"]),
        )
    x, y, _, _ = _SUBJECT_CACHE[key]
    return x, y


def _get_model(
    run_id: str, subject: str, decoder: str, dataset: str
) -> tuple[Any, tuple[np.ndarray, np.ndarray, tuple[str, ...], float]]:
    """Обучить (один раз, в кэше) декодер на train-сессии испытуемого."""
    key = (subject, decoder, dataset)
    if key not in _MODEL_CACHE:
        path = get_settings().data_dir / dataset / f"{subject}.npz"
        data = np.load(path, allow_pickle=True)
        x_train = data["x_train"].astype(np.float64)
        y_train = data["y_train"].astype(np.int64)
        model = make_decoder(decoder)
        model.fit(x_train, y_train)
        _MODEL_CACHE[key] = model
    return _MODEL_CACHE[key], _SUBJECT_CACHE.get((dataset, subject), (None, None, (), 0.0))  # type: ignore[return-value]


@router.post("/preview", response_model=None)
def preview(req: PreviewRequest) -> dict[str, Any]:
    """POST /api/preview: деградированный триал + вероятности до/после (FR-2.2).

    Никакого fit в запросе: модель берётся из LRU-кэша (NFR-3 ≤ 150 мс).
    """
    _require_artifacts()
    cfg = _cached_artifact(req.run_id, "config")
    dataset = str(cfg.get("dataset", "bnci2014_001"))
    data = _load_subject(dataset, req.subject)
    if data is None:
        raise NotFound(f"испытуемый {req.subject!r} не найден в кэше данных")
    x_test, y_test = data
    if req.trial_idx >= x_test.shape[0]:
        raise HTTPException(
            status_code=422,
            detail=f"trial_idx {req.trial_idx} вне диапазона (0..{x_test.shape[0] - 1})",
        )
    if req.axis not in AXES:
        raise BadRequest(f"неизвестная ось {req.axis!r}")

    subject = req.subject
    model, _ = _get_model(req.run_id, subject, req.decoder, dataset)
    ch_names, sfreq = _ch_names_sfreq(dataset, subject)
    trial = x_test[req.trial_idx : req.trial_idx + 1]
    probs_before = model.predict_proba(trial)[0]

    rng = np.random.default_rng(
        degradation_seed(int(cfg.get("seed", 42)), subject, req.axis, req.level)
    )
    trial_deg = apply_degradation(trial, req.axis, req.level, ch_names, sfreq, rng)
    probs_after = model.predict_proba(trial_deg)[0]

    predicted_after = int(np.argmax(probs_after))
    accepted = bool(probs_after.max() >= req.tau)
    return {
        "signal_before": np.round(trial[0], 6).tolist(),
        "signal_after": np.round(trial_deg[0], 6).tolist(),
        "probs_before": [round(float(p), 6) for p in probs_before],
        "probs_after": [round(float(p), 6) for p in probs_after],
        "predicted_before": int(np.argmax(probs_before)),
        "predicted_after": predicted_after,
        "accepted": accepted,
        "tau": req.tau,
        "y_true": int(y_test[req.trial_idx]),
        "ch_names": list(ch_names),
        "sfreq": sfreq,
    }


def _ch_names_sfreq(dataset: str, subject: str) -> tuple[tuple[str, ...], float]:
    key = (dataset, subject)
    if key not in _SUBJECT_CACHE:
        _load_subject(dataset, subject)
    x = _SUBJECT_CACHE.get(key)
    if x is None:
        raise NotFound(f"кэш {dataset}/{subject} не найден")
    return x[2], x[3]


@router.get("/runs/{run_id}/per_subject")
def run_per_subject(run_id: str) -> dict[str, Any]:
    _require_artifacts()
    return _cached_artifact(run_id, "per_subject")
