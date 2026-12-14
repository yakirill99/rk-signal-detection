"""Общие фикстуры и опции pytest. --update-golden обновляет golden-файлы."""

from __future__ import annotations


def pytest_addoption(parser: object) -> None:
    """--update-golden: перезаписать golden-файлы вместо сравнения."""
    parser.addoption(
        "--update-golden",
        action="store_true",
        default=False,
        help="обновить golden-файлы текущими значениями",
    )
