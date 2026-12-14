# Бэкенд: multi-stage, uv (Стек §4).
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS deps
WORKDIR /app
COPY pyproject.toml uv.lock* ./
RUN uv sync --frozen --no-dev --no-install-project

FROM python:3.13-slim-bookworm AS runtime
WORKDIR /app
COPY --from=deps /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" \
    DEGRADATION_DATA_DIR=/data/cache/epochs \
    DEGRADATION_ARTIFACTS_DIR=/data/artifacts \
    PYTHONUNBUFFERED=1
COPY degradation ./degradation
COPY scripts ./scripts
COPY configs ./configs
EXPOSE 8000
# офлайн-демо: артефакты и кэш монтируются read-only
CMD ["uvicorn", "degradation.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
