"""Генерация openapi.json: python -m degradation.openapi (план T5.0).

Пишет схему в stdout; just openapi кладёт её в frontend/src/api/openapi.json.
"""

from __future__ import annotations

import json
import sys

from degradation.api.app import app


def main() -> int:
    schema = app.openapi()
    json.dump(schema, sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
