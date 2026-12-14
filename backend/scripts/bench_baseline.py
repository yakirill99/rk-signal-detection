"""Быстрая проверка baseline декодеров на BNCI 2a (план T3.1, КП).

Не тест CI: скрипт для ручной проверки коридора session-to-session
(CSP+LDA ≥ 60%, TS+LR ≥ 62%) и времени fit. Запуск: uv run python scripts/bench_baseline.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from degradation.core.decoders import make_decoder  # noqa: E402
from degradation.core.metrics import accuracy  # noqa: E402

CACHE = Path(__file__).resolve().parents[2].parent / "data" / "cache" / "epochs" / "bnci2014_001"


def main() -> None:
    decoders = ["csp_lda", "fbcsp_svm", "mdm", "ts_lr"]
    acc_by_decoder: dict[str, list[float]] = {d: [] for d in decoders}
    for npz in sorted(CACHE.glob("*.npz")):
        data = np.load(npz, allow_pickle=True)
        x_tr, y_tr = data["x_train"], data["y_train"]
        x_te, y_te = data["x_test"], data["y_test"]
        times: dict[str, float] = {}
        for name in decoders:
            model = make_decoder(name)
            t0 = time.perf_counter()
            model.fit(x_tr, y_tr)
            pred = model.predict(x_te)
            dt = time.perf_counter() - t0
            times[name] = dt
            acc_by_decoder[name].append(accuracy(y_te, pred))
        print(
            "  "
            + "  ".join(
                f"{n}: acc={acc_by_decoder[n][-1]:.3f} fit={times[n]:.1f}s" for n in decoders
            )
        )
    print("\n=== медианы по 9 испытуемым ===")
    for name in decoders:
        accs = acc_by_decoder[name]
        stats = f"median={np.median(accs):.3f}  mean={np.mean(accs):.3f}  min={np.min(accs):.3f}"
        print(f"{name}: {stats}")


if __name__ == "__main__":
    main()
