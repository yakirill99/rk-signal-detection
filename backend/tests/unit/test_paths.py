"""Инвариант путей (план S5/S7): свип и API обязаны писать/читать один каталог артефактов.

Ловит расхождение «just run посчитал, а API не видит прогон».
"""

from __future__ import annotations

from pathlib import Path

from degradation.settings import Settings

BACKEND_ROOT = Path(__file__).resolve().parents[2]


def test_artifacts_paths_consistent() -> None:
    """settings — единственный источник: и свип, и API берут пути из него."""
    s = Settings()
    # свип берёт пути из Settings, а не из модульных констант
    src = (BACKEND_ROOT / "degradation" / "sweep" / "__main__.py").read_text(encoding="utf-8")
    assert "get_settings()" in src, "свип должен брать пути из Settings, а не из констант"
    assert "settings.artifacts_dir" in src
    # Settings по умолчанию указывает внутрь репозитория (артефакты коммитим)
    assert s.artifacts_dir == BACKEND_ROOT.parent / "artifacts"


def test_data_dir_is_outside_repo() -> None:
    """Данные (1.8 ГБ) не должны попадать внутрь репозитория: рядом с ним."""
    s = Settings()
    repo_root = BACKEND_ROOT.parent
    assert repo_root not in s.data_dir.resolve().parents, (
        f"data/ внутри репозитория ({s.data_dir}) — испортит git"
    )
