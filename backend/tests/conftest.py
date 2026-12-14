"""Общие фикстуры и опции pytest. --update-golden обновляет golden-файлы."""

from __future__ import annotations

import pytest


def pytest_addoption(parser: object) -> None:
    """--update-golden: перезаписать golden-файлы вместо сравнения."""
    parser.addoption(
        "--update-golden",
        action="store_true",
        default=False,
        help="обновить golden-файлы текущими значениями",
    )


@pytest.fixture(autouse=True)
def _reset_settings_cache() -> None:
    """Сбрасывать кэш get_settings вокруг каждого теста.

    Фикстуры (tiny_env, sweep_env) подменяют DEGRADATION_* env через
    monkeypatch; после теста env снимается, но lru_cache в get_settings
    держит Settings с чужими путями. Сброс гарантирует чистоту.
    """
    from degradation.settings import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
