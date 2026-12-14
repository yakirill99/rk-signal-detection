"""Конфиг из env (pydantic-settings, Стек §4.2)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Пути к данным и артефактам, параметры кэшей. Переопределяются env."""

    data_dir: Path = REPO_ROOT.parent / "data" / "cache" / "epochs"
    artifacts_dir: Path = REPO_ROOT / "artifacts"
    log_level: str = "INFO"
    max_workers: int = 4
    preview_cache: int = 256
    default_seed: int = 42

    model_config = {"env_prefix": "DEGRADATION_"}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Синглтон настроек (env читается один раз)."""
    return Settings()
