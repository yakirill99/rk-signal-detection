"""Пакет degradation: ядро (core) без I/O, сервисы (services) с I/O, транспорт (api)."""

__version__ = "0.1.0"

from degradation.core import types

__all__ = ["types", "__version__"]
