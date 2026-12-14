"""Сервисы I/O: чтение кэша эпох, запись артефактов прогона (ADR-0002).

Ядро не знает про файлы (ADR-0001) — весь диск живёт здесь.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from degradation.core.sweep import RunResult, SubjectData, config_hash


def load_subject_npz(
    path: Path, session: str = "test"
) -> tuple[np.ndarray, np.ndarray, tuple[str, ...], float]:
    """Читать один npz кэша: возвращает X, y, ch_names, sfreq (сессия train или test)."""
    data = np.load(path, allow_pickle=True)
    if session == "train":
        x = data["x_train"]
        y = data["y_train"]
    else:
        x = data["x_test"]
        y = data["y_test"]
    ch_names = tuple(str(c) for c in data["ch_names"].tolist())
    sfreq = float(data["sfreq"])
    return x.astype(np.float64), y.astype(np.int64), ch_names, sfreq


def load_all_subjects(cache_dir: Path, dataset: str) -> list[SubjectData]:
    """Собрать SubjectData по всем npz датасета (train+test вместе)."""
    subjects: list[SubjectData] = []
    for path in sorted((cache_dir / dataset).glob("*.npz")):
        x_train, y_train, ch_names, sfreq = load_subject_npz(path, "train")
        x_test, y_test, _, _ = load_subject_npz(path, "test")
        subjects.append(
            SubjectData(
                subject=path.stem,
                dataset=dataset,
                x_train=x_train,
                y_train=y_train,
                x_test=x_test,
                y_test=y_test,
                ch_names=ch_names,
                sfreq=sfreq,
            )
        )
    return subjects


def run_id_for(config: dict[str, Any], date: str) -> str:
    """run_id = <дата>-<хэш_конфига> (ADR-0002)."""
    return f"{date}-{config_hash(config)}"


def write_run_artifacts(
    out_dir: Path,
    config: dict[str, Any],
    summary: dict[str, Any],
    per_subject: dict[str, Any],
    curves: dict[str, Any],
    channels: dict[str, Any],
    abstain: dict[str, Any],
    manifest: dict[str, Any],
) -> None:
    """Записать все артефакты прогона в каталог out_dir (JSON, сортированные ключи)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    payloads: dict[str, Any] = {
        "config": config,
        "summary": summary,
        "per_subject": per_subject,
        "curves": curves,
        "channels": channels,
        "abstain": abstain,
        "manifest": manifest,
    }
    for name, payload in payloads.items():
        target = out_dir / f"{name}.json"
        target.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )


def summarize_results(results: list[RunResult]) -> dict[str, Any]:
    """Сводка по прогону: медианы accuracy/kappa по декодер × ось × уровень + ДИ."""
    # группировка: (decoder, axis, level) -> список метрик по испытуемым
    grouped: dict[tuple[str, str, float], list[dict[str, float | int]]] = {}
    for r in results:
        key = (r.decoder, r.axis, r.level)
        grouped.setdefault(key, []).append(r.metrics)

    summary: dict[str, Any] = {}
    for (decoder, axis, level), metrics_list in sorted(grouped.items()):
        accs = [m["accuracy"] for m in metrics_list]
        kappas = [m["kappa"] for m in metrics_list]
        f1s = [m["macro_f1"] for m in metrics_list]
        n_total = int(sum(int(m["n"]) for m in metrics_list))
        summary[f"{decoder}|{axis}|{level}"] = {
            "accuracy_median": float(np.median(accs)),
            "accuracy_mean": float(np.mean(accs)),
            "accuracy_min": float(np.min(accs)),
            "accuracy_max": float(np.max(accs)),
            "accuracy_ci_lo": float(np.min([m["ci_lo"] for m in metrics_list])),
            "accuracy_ci_hi": float(np.max([m["ci_hi"] for m in metrics_list])),
            "kappa_median": float(np.median(kappas)),
            "macro_f1_median": float(np.median(f1s)),
            "n_subjects": len(metrics_list),
            "n_trials": n_total,
        }
    return summary


def build_curves(results: list[RunResult], axes_meta: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Точки для LineChart Э3: по декодерам серии (level → median accuracy/kappa)."""
    decoders = sorted({r.decoder for r in results})
    curves: dict[str, Any] = {"axes": {}, "decoders": decoders}
    for decoder in decoders:
        for axis, meta in axes_meta.items():
            pts = [
                (r.level, r.metrics["accuracy"], r.metrics["kappa"])
                for r in results
                if r.decoder == decoder and r.axis == axis and r.level >= 0
            ]
            if not pts:
                continue
            pts.sort()
            curves["axes"].setdefault(axis, {"label": meta["label"], "unit": meta["unit"]})
            key = f"{decoder}|{axis}"
            curves[key] = {
                "levels": [p[0] for p in pts],
                "accuracy": [p[1] for p in pts],
                "kappa": [p[2] for p in pts],
            }
    # baseline отдельно
    for decoder in decoders:
        rows = [r for r in results if r.decoder == decoder and r.axis == "baseline"]
        if rows:
            curves[f"baseline|{decoder}"] = {
                "accuracy_median": float(np.median([p.metrics["accuracy"] for p in rows])),
                "kappa_median": float(np.median([p.metrics["kappa"] for p in rows])),
            }
    return curves


def build_abstain_payload(results: list[RunResult]) -> dict[str, Any]:
    """payload для Э5: coverage/risk кривые по декодер × ось × уровень."""
    out: dict[str, Any] = {
        "taus": [round(t, 2) for t in sorted({p["tau"] for r in results for p in r.abstain_points})]
    }
    for r in results:
        key = f"{r.decoder}|{r.axis}|{r.level}"
        out[key] = {
            "points": r.abstain_points,
            "working_point": r.working_point,
        }
    return out


def result_to_row(r: RunResult) -> dict[str, Any]:
    """Строка per_subject.json для одного RunResult."""
    return {
        "subject": r.subject,
        "decoder": r.decoder,
        "axis": r.axis,
        "level": r.level,
        **r.metrics,
        "working_point": r.working_point,
    }


@lru_cache(maxsize=64)
def read_artifact(run_dir: Path, name: str) -> dict[str, Any]:
    """Прочитать JSON-артефакт прогона (кэш LRU)."""
    path = run_dir / f"{name}.json"
    if not path.exists():
        raise FileNotFoundError(f"артефакт {name} не найден в {run_dir}")
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return payload


def list_runs(artifacts_dir: Path) -> list[dict[str, Any]]:
    """Список прогонов: id, дата, конфиг-хэш (по каталогам)."""
    runs: list[dict[str, Any]] = []
    if not artifacts_dir.exists():
        return runs
    for d in sorted(artifacts_dir.iterdir()):
        if not d.is_dir():
            continue
        cfg = d / "config.json"
        has_summary = (d / "summary.json").exists()
        runs.append(
            {
                "id": d.name,
                "has_summary": has_summary,
                "has_config": cfg.exists(),
            }
        )
    return runs


__all__ = [
    "load_subject_npz",
    "load_all_subjects",
    "run_id_for",
    "write_run_artifacts",
    "summarize_results",
    "build_curves",
    "build_abstain_payload",
    "result_to_row",
    "read_artifact",
    "list_runs",
    "asdict",
]
