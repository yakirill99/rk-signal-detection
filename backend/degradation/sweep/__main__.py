"""Запуск свипа: python -m degradation.sweep --config configs/demo.yaml.

Собирает SubjectData из кэша, гоняет iter_sweep, пишет артефакты
в artifacts/runs/<run_id>/ (ADR-0002), печатает время и сводку.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from degradation.core.sweep import (
    AXES,
    TARGETED_SETS,
    channel_importance,
    failure_point,
    iter_sweep,
)
from degradation.services.store import (
    build_abstain_payload,
    build_curves,
    load_all_subjects,
    result_to_row,
    run_id_for,
    summarize_results,
    write_run_artifacts,
)

# .../repo/backend/degradation/sweep/__main__.py → parents[3] = repo
# data/ живёт рядом с репо (в .gitignore), артефакты — внутри репо (ADR-0002):
# API ищет их в <repo>/artifacts/runs, значит свип обязан писать туда же.
# Пути — через Settings (env DEGRADATION_DATA_DIR/DEGRADATION_ARTIFACTS_DIR):
# единственный источник, чтобы тесты и свип не расходились (ревью, блокер №1).
from degradation.settings import get_settings

REPO_ROOT = Path(__file__).resolve().parents[3]


def load_config(path: Path) -> dict[str, Any]:
    """Прочитать YAML-конфиг прогона."""
    import yaml

    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    return dict(cfg)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Свип деградаций")
    parser.add_argument("--config", default="configs/demo.yaml")
    parser.add_argument("--artifacts-dir", default=None)
    args = parser.parse_args(argv)

    cfg_path = Path(args.config)
    config = load_config(cfg_path)
    settings = get_settings()
    data_dir, artifacts_dir = settings.data_dir, settings.artifacts_dir
    seed = int(config.get("seed", 42))
    dataset = config.get("dataset", "bnci2014_001")
    decoders = list(config.get("decoders", ["csp_lda", "fbcsp_svm", "mdm", "ts_lr"]))
    axes = list(config.get("axes", ["a1", "a2", "a3", "a4"]))
    bootstrap_n = int(config.get("bootstrap_n", 1000))

    levels_by_axis: dict[str, list[float]] = {}
    for axis in axes:
        levels_by_axis[axis] = [
            float(x) for x in config.get("levels", {}).get(axis, AXES[axis]["levels"])
        ]

    print(f"дата: {data_dir}, датасет: {dataset}, декодеры: {decoders}, оси: {axes}")
    subjects = load_all_subjects(data_dir, dataset)
    if not subjects:
        print("кэш пуст; запустите just data")
        return 1
    n_max = int(config.get("max_subjects", 0))
    if n_max:
        subjects = subjects[:n_max]

    t0 = time.perf_counter()
    results = list(
        iter_sweep(
            subjects, decoders, axes, levels_by_axis, base_seed=seed, bootstrap_n=bootstrap_n
        )
    )
    elapsed = time.perf_counter() - t0
    print(f"свип: {len(results)} ячеек за {elapsed:.1f} с")

    summary = summarize_results(results)
    per_subject = {"rows": [result_to_row(r) for r in results]}
    curves = build_curves(results, AXES)
    abstain = build_abstain_payload(results)

    # важность каналов для лучшего декодера (по медиане baseline) — Э4
    best_decoder = max(
        (d for d in decoders),
        key=lambda d: next(
            (v["accuracy_median"] for k, v in summary.items() if k.startswith(f"{d}|baseline|")),
            0.0,
        ),
    )
    channels_payload: dict[str, Any] = {}
    from degradation.core.decoders import make_decoder

    for data in subjects:
        model = make_decoder(best_decoder)
        model.fit(data.x_train, data.y_train)
        imp = channel_importance(model, data.x_test, data.y_test, data.ch_names, data.sfreq)
        # прицельные наборы: точность при обнулении C3/Cz/C4
        from degradation.core.sweep import targeted_channel_drop

        tgt = targeted_channel_drop(
            model, data.x_test, data.y_test, data.ch_names, TARGETED_SETS["c3c4cz"]
        )
        imp["targeted_c3czc4_acc"] = round(tgt, 6)
        channels_payload[data.subject] = imp
    channels_payload["_meta"] = {
        "decoder": best_decoder,
        "sets": {k: list(v) for k, v in TARGETED_SETS.items()},
    }

    # точки отказа по осям A1/A2/A3/A4 для каждого декодера
    failure: dict[str, Any] = {}
    for axis in axes:
        curves_axis: dict[str, list[tuple[float, float]]] = {}
        baseline_acc: dict[str, float] = {}
        for d in decoders:
            key = f"{d}|{axis}"
            if key not in curves:
                continue
            levels_l = curves[key]["levels"]
            # медиана accuracy по испытуемым на каждом уровне уже в summary
            pts = []
            for lv, acc in zip(
                levels_l,
                [summary[f"{d}|{axis}|{lv}"]["accuracy_median"] for lv in levels_l],
                strict=False,
            ):
                pts.append((float(lv), float(acc)))
            curves_axis[d] = pts
            base_key = f"{d}|baseline|-1.0"
            if base_key in summary:
                baseline_acc[d] = float(summary[base_key]["accuracy_median"])
        failure[axis] = failure_point(curves_axis, baseline_acc) or {}

    date = datetime.now(UTC).strftime("%Y%m%d")
    run_config = {
        "dataset": dataset,
        "decoders": decoders,
        "axes": axes,
        "levels": levels_by_axis,
        "seed": seed,
        "bootstrap_n": bootstrap_n,
        "max_subjects": n_max,
    }
    run_id = config.get("run_id", f"demo-seed{seed}") or run_id_for(run_config, date)
    manifest = {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "run_id": run_id,
        "git_sha": _git_sha(),
        "elapsed_sec": round(elapsed, 2),
        "n_cells": len(results),
        "failure_points": failure,
    }

    out_dir = (
        (Path(args.artifacts_dir) if args.artifacts_dir else artifacts_dir).resolve()
        / "runs"
        / str(run_id)
    )
    write_run_artifacts(
        out_dir, run_config, summary, per_subject, curves, channels_payload, abstain, manifest
    )
    print(f"артефакты: {out_dir}")
    print(f"точки отказа: {json.dumps(failure, ensure_ascii=False)}")
    return 0


def _git_sha() -> str:
    import subprocess

    try:
        return subprocess.run(  # noqa: S603, S607
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            cwd=REPO_ROOT,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


if __name__ == "__main__":
    sys.exit(main())
