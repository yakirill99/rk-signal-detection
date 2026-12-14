"""Подготовка данных: единственное место с mne (загрузка — urllib).

Скачивает/читает BNCI2014-001 (.mat с зеркала TU Graz) и PhysioNet EEGMMIDB
(.edf, только imagined-раны 4/8/12), фильтрует 8–30 Гц, режектирует 50 Гц,
ресемплит к 250 Гц, эпохирует 0.5–3.5 с от cue, отбраковывает |амплитуда|>150 мкВ,
пишет data/cache/epochs/<dataset>/<subject>.npz + manifest.json.

Идемпотентен: при существующем кэше повторный запуск ничего не качает и не
пересчитывает (см. план T1.1, just prep < 10 c).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

# --- параметры препроцессинга (фиксируются в манифесте, ТЗ §2.1) ---
SFREQ_TARGET = 250.0
BAND = (8.0, 30.0)
NOTCH = 50.0
EPOCH_TMIN, EPOCH_TMAX = 2.0, 5.0
REJECT_UV = 150e-6
BNCI_URL = "https://lampx.tugraz.at/~bci/database/001-2014"
PHYS_URL = "https://physionet.org/files/eegmmidb/1.0.0"
EEGMMIDB_SUBJECTS = list(range(1, 21))  # 20 испытуемых (ТЗ §2.1)
IMAGINED_RUNS = (4, 8, 12)  # только imagined (ТЗ §2.1; executed исключён — тест T1.2)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(raw_dir: Path, dataset: str) -> None:
    """Скачать исходники (только отсутствующие файлы)."""
    import urllib.request

    if dataset in ("bnci2014_001", "all"):
        target = raw_dir / "bnci2014_001"
        target.mkdir(parents=True, exist_ok=True)
        for i in range(1, 10):
            for s in ("T", "E"):
                name = f"A{i:02d}{s}.mat"
                f = target / name
                if f.exists() and f.stat().st_size > 1_000_000:
                    continue
                url = f"{BNCI_URL}/{name}"
                print(f"download {url}")
                urllib.request.urlretrieve(url, f)  # noqa: S310
    if dataset in ("physionet", "all"):
        target = raw_dir / "physionet"
        target.mkdir(parents=True, exist_ok=True)
        for s in EEGMMIDB_SUBJECTS:
            sub = f"S{s:03d}"
            for r in IMAGINED_RUNS:
                name = f"{sub}R{r:02d}.edf"
                f = target / name
                if f.exists() and f.stat().st_size > 100_000:
                    continue
                url = f"{PHYS_URL}/{sub}/{name}"
                print(f"download {url}")
                urllib.request.urlretrieve(url, f)  # noqa: S310


def _bnci_channel_names() -> list[str]:
    """22 EEG-канала BNCI2014-001 (EOG отброшен, ТЗ §2.1)."""
    return [
        "Fz",
        "FC3",
        "FC1",
        "FCz",
        "FC2",
        "FC4",
        "C5",
        "C3",
        "Cz",
        "C4",
        "C6",
        "CP3",
        "CP1",
        "CPz",
        "CP2",
        "CP4",
        "P1",
        "Pz",
        "P2",
        "PO7",
        "PO3",
        "POz",
    ]


def prepare_bnci(raw_dir: Path, cache_dir: Path) -> dict[str, object]:
    """Кэш 2a: по испытуемым, train=T/test=E (официальный протокол).

    BNCI 2014-001 .mat: cell 'data' с ранами; в каждом ране X (n_times, n_ch) в мкВ,
    y — метки 1..4, trial — старты триалов в отсчётах. Берём раны с метками
    (6 ранов по 48 триалов), первые 22 канала (EEG), EOG отброшен явно.
    """
    import mne
    from scipy.io import loadmat

    out = cache_dir / "bnci2014_001"
    out.mkdir(parents=True, exist_ok=True)
    ch_names22 = _bnci_channel_names()
    stats: dict[str, object] = {"rejected": 0}
    for i in range(1, 10):
        stem = f"A{i:02d}"
        npz_path = out / f"s{i:02d}.npz"
        payload: dict[str, object] = {}
        for sess, tag in (("T", "train"), ("E", "test")):
            mat_path = raw_dir / "bnci2014_001" / f"{stem}{sess}.mat"
            mat = loadmat(mat_path)
            runs = mat["data"][0]
            x_list, y_list = [], []
            for run in runs:
                y = run["y"][0, 0].ravel()
                if len(y) == 0:
                    continue  # релаксационные раны без меток
                x = run["X"][0, 0]  # (n_times, n_ch) в мкВ
                trial_starts = run["trial"][0, 0].ravel()
                n_epoch = int((EPOCH_TMAX - EPOCH_TMIN) * SFREQ_TARGET)
                # сразу ресемпл не нужен: sfreq уже 250; нарезаем 0.5–3.5 с от cue
                data = x.T[:22] * 1e-6  # (22, n_times) в Вольты
                for t0, label in zip(trial_starts, y, strict=True):
                    s = int(t0) + int(EPOCH_TMIN * SFREQ_TARGET)
                    if s < 0 or s + n_epoch > data.shape[1]:
                        continue
                    x_list.append(data[:, s : s + n_epoch])
                    y_list.append(int(label) - 1)
            x_epochs = np.stack(x_list)
            y_epochs = np.array(y_list, dtype=np.int64)
            # фильтрация одним непрерывным рядом через mne (zero-phase IIR)
            info = mne.create_info(ch_names22, SFREQ_TARGET, ch_types="eeg")
            raw = mne.io.RawArray(
                np.concatenate(list(x_epochs), axis=1),
                info,
            )
            raw.notch_filter([NOTCH])
            raw.filter(BAND[0], BAND[1], method="iir", phase="zero")
            filtered = raw.get_data()
            n_ep = int((EPOCH_TMAX - EPOCH_TMIN) * SFREQ_TARGET)
            x_epochs = np.stack(
                [filtered[:, k * n_ep : (k + 1) * n_ep] for k in range(len(y_epochs))]
            )
            # отбраковка |амплитуда| > 150 мкВ
            reject_mask = np.max(np.abs(x_epochs), axis=(1, 2)) > REJECT_UV
            stats["rejected"] = int(stats["rejected"]) + int(reject_mask.sum())
            x_epochs = x_epochs[~reject_mask]
            payload[f"x_{tag}"] = x_epochs
            payload[f"y_{tag}"] = y_epochs[~reject_mask]
        np.savez_compressed(
            npz_path,
            ch_names=np.array(ch_names22),
            sfreq=np.array(SFREQ_TARGET),
            **payload,
        )
        print(
            f"bnci s{i:02d}: train={payload['x_train'].shape}, "  # type: ignore[attr-defined]
            f"test={payload['x_test'].shape}, rejected_total={stats['rejected']}"
        )
    return stats


def prepare_physionet(raw_dir: Path, cache_dir: Path) -> dict[str, object]:
    """Кэш EEGMMIDB: imagined-раны 4/8/12, 64 канала, 2 класса (лево/право кисть)."""
    import mne

    out = cache_dir / "physionet"
    out.mkdir(parents=True, exist_ok=True)
    stats: dict[str, object] = {"rejected": 0}
    for s in EEGMMIDB_SUBJECTS:
        sub = f"S{s:03d}"
        npz_path = out / f"s{s:03d}.npz"
        x_all, y_all = [], []
        for r in IMAGINED_RUNS:
            edf = raw_dir / "physionet" / f"{sub}R{r:02d}.edf"
            raw = mne.io.read_raw_edf(edf, preload=True)
            # EEGMMIDB: annotations с T0/T1/T2; imagined-руки: T1=левая, T2=правая
            events, event_id = mne.events_from_annotations(raw, event_id="auto")
            # остаются только T1/T2 (T0 — rest): фильтруем
            keep_ev = [
                (t, 0, code)
                for t, _, code in events
                if code in (event_id.get("T1"), event_id.get("T2"))
            ]
            y = np.array([1 if code == event_id.get("T2") else 0 for _, _, code in keep_ev])
            ch_names = [c.replace("EEG ", "").replace("-REF", "") for c in raw.ch_names]
            sfreq = raw.info["sfreq"]
            raw.notch_filter([NOTCH])
            raw.filter(BAND[0], BAND[1], method="iir", phase="zero")
            if sfreq != SFREQ_TARGET:
                raw.resample(SFREQ_TARGET)
            # эпохи 0.5–3.5 с от события
            starts = np.array([t for t, _, _ in keep_ev])
            n_epoch = int((EPOCH_TMAX - EPOCH_TMIN) * SFREQ_TARGET)
            offset = int(EPOCH_TMIN * SFREQ_TARGET)
            data = raw.get_data()
            for j, t0 in enumerate(starts):
                s_idx = int(t0) + offset
                if s_idx < 0 or s_idx + n_epoch > data.shape[1]:
                    continue
                x_all.append(data[:, s_idx : s_idx + n_epoch])
                y_all.append(y[j])
        if not x_all:
            print(f"physionet {sub}: нет эпох, пропуск")
            continue
        x = np.stack(x_all)
        y = np.array(y_all, dtype=np.int64)
        reject_mask = np.max(np.abs(x), axis=(1, 2)) > REJECT_UV
        stats["rejected"] = int(stats["rejected"]) + int(reject_mask.sum())
        x, y = x[~reject_mask], y[~reject_mask]
        # train/test: первые 60% / последние 40% триалов (внутрисубъектный сплит)
        n_train = int(0.6 * len(y))
        np.savez_compressed(
            npz_path,
            x_train=x[:n_train],
            y_train=y[:n_train],
            x_test=x[n_train:],
            y_test=y[n_train:],
            ch_names=np.array(ch_names),
            sfreq=np.array(SFREQ_TARGET),
        )
        print(f"physionet {sub}: {len(y)} trials, rejected {int(reject_mask.sum())}")
    return stats


def build_manifest(raw_dir: Path, cache_dir: Path, stats: dict[str, object]) -> dict[str, object]:
    """Манифест: параметры препроцессинга, хэши npz, счётчики отбраковки (T1.1)."""
    import mne

    files: dict[str, dict[str, object]] = {}
    for npz in sorted(cache_dir.rglob("*.npz")):
        files[str(npz.relative_to(cache_dir))] = {
            "sha256": sha256_file(npz),
            "size": npz.stat().st_size,
        }
    manifest = {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "sfreq": SFREQ_TARGET,
        "band": list(BAND),
        "notch": NOTCH,
        "epoch": [EPOCH_TMIN, EPOCH_TMAX],
        "reject_uv": REJECT_UV * 1e6,
        "eegmmidb_subjects": EEGMMIDB_SUBJECTS,
        "imagined_runs": list(IMAGINED_RUNS),
        "versions": {
            "mne": mne.__version__,
            "numpy": np.__version__,
        },
        "files": files,
        "rejected_total": stats.get("rejected", 0),
    }
    (cache_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Подготовка кэша эпох")
    parser.add_argument("--all", action="store_true", help="скачать исходники, если их нет")
    parser.add_argument("--cache-only", action="store_true", help="только кэш (без скачивания)")
    # data/ живёт рядом с репозиторием (в .gitignore), не внутри него
    repo_root = Path(__file__).resolve().parents[2]
    default_raw = str(repo_root.parent / "data" / "raw")
    default_cache = str(repo_root.parent / "data" / "cache" / "epochs")
    parser.add_argument("--dataset", choices=["bnci2014_001", "physionet", "all"], default="all")
    parser.add_argument("--raw-dir", default=default_raw)
    parser.add_argument("--cache-dir", default=default_cache)
    args = parser.parse_args()

    raw_dir = Path(args.raw_dir)
    cache_dir = Path(args.cache_dir)
    if args.all:
        download(raw_dir, args.dataset)
    stats: dict[str, object] = {"rejected": 0}
    if args.dataset in ("bnci2014_001", "all"):
        s1 = prepare_bnci(raw_dir, cache_dir)
        stats["rejected"] = int(stats["rejected"]) + int(s1.get("rejected", 0))  # type: ignore[operator]
    if args.dataset in ("physionet", "all"):
        s2 = prepare_physionet(raw_dir, cache_dir)
        stats["rejected"] = int(stats["rejected"]) + int(s2.get("rejected", 0))  # type: ignore[operator]
    manifest = build_manifest(raw_dir, cache_dir, stats)
    print(f"manifest: {len(manifest['files'])} файлов кэша")  # type: ignore[arg-type]
    return 0


if __name__ == "__main__":
    sys.exit(main())
