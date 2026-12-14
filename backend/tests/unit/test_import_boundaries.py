"""Тест границ импортов (план T0.4).

Ядро degradation/core должно оставаться чистым (ADR-0001): без I/O, HTTP и тяжёлых
библиотек. Иначе тесты требуют моков, и первым делом ломается детерминизм свипа.
Этот тест сканирует AST и падает, если в core появился запрещённый импорт.
"""

from __future__ import annotations

import ast
from pathlib import Path

CORE_DIR = Path(__file__).resolve().parents[2] / "degradation" / "core"
PKG_DIR = Path(__file__).resolve().parents[2] / "degradation"

# В core запрещено всё, что касается окружения: файлы, время, сеть, тяжёлые пакеты.
FORBIDDEN_IN_CORE = {
    "mne",
    "moabb",
    "fastapi",
    "uvicorn",
    "orjson",
    "os",
    "pathlib",
    "time",
    "json",
    "httpx",
}
# В пакете degradation целиком запрещены mne/moabb (только scripts/prepare_data.py).
FORBIDDEN_IN_PKG = {"mne", "moabb"}


def _imports_of(tree: ast.AST) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module.split(".")[0])
    return found


def _py_files(directory: Path) -> list[Path]:
    return sorted(p for p in directory.rglob("*.py") if p.name != "__init__.py")


def test_core_has_no_io_imports() -> None:
    files = _py_files(CORE_DIR)
    assert files, "в core должны быть модули"
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        bad = _imports_of(tree) & FORBIDDEN_IN_CORE
        assert not bad, (
            f"{path.relative_to(CORE_DIR.parent.parent)}: запрещённый импорт {bad} в core"
        )


def test_package_has_no_mne_moabb() -> None:
    for path in _py_files(PKG_DIR):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        bad = _imports_of(tree) & FORBIDDEN_IN_PKG
        assert not bad, f"{path.relative_to(PKG_DIR)}: mne/moabb разрешены только в scripts/"
