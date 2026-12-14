"""Инвариант путей (план S5/S7): свип и API обязаны писать/читать один каталог артефактов.

Ловит расхождение «just run посчитал, а API не видит прогон».
"""

from __future__ import annotations

from pathlib import Path

from degradation.settings import Settings


def test_artifacts_paths_consistent() -> None:
    """sweep.ARTIFACTS_DIR == settings.artifacts_dir == <repo>/artifacts."""
    from degradation.sweep.__main__ import ARTIFACTS_DIR

    settings = Settings()
    assert ARTIFACTS_DIR.resolve() == settings.artifacts_dir.resolve(), (
        f"свип пишет в {ARTIFACTS_DIR}, API читает из {settings.artifacts_dir}; "
        "прогон не будет виден в демо"
    )


def test_data_dir_is_outside_repo() -> None:
    """Данные (1.8 ГБ) не должны попадать внутрь репозитория: рядом с ним."""
    from degradation.sweep.__main__ import DATA_DIR

    repo_root = Path(__file__).resolve().parents[3]
    assert repo_root not in DATA_DIR.resolve().parents, (
        f"data/ внутри репозитория ({DATA_DIR}) — испортит git"
    )
