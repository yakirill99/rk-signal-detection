default:
    @just --list

# ---------- инструменты ----------
tools:
    mise install && uv tool install pre-commit && pre-commit install

# ---------- зависимости ----------
sync:
    cd backend && uv sync

web-sync:
    cd frontend && pnpm install --frozen-lockfile

# ---------- данные ----------
data:
    cd backend && uv run --extra prep python -m scripts.prepare_data --all

prep:
    cd backend && uv run --extra prep python -m scripts.prepare_data --cache-only

# ---------- прогон и API ----------
run config="configs/demo.yaml":
    cd backend && uv run python -m degradation.sweep --config {{config}}

serve:
    cd backend && uv run uvicorn degradation.api.app:app --reload --port 8000

web:
    cd frontend && pnpm dev

# ---------- качество ----------
test:
    cd backend && uv run pytest tests --cov --cov-report=term-missing

lint:
    cd backend && uv run ruff check . && uv run ruff format --check .

fmt:
    cd backend && uv run ruff format . && uv run ruff check --fix .

typecheck:
    cd backend && uv run mypy

web-test:
    cd frontend && pnpm test

web-lint:
    cd frontend && pnpm lint

web-build:
    cd frontend && pnpm build

# полный чек одним вызовом
check: lint typecheck test web-lint web-test web-build
    @echo "=== just check: OK ==="

# ---------- контракт API ----------
openapi:
    cd backend && uv run python -m degradation.openapi > ../frontend/src/api/openapi.json
    cd frontend && pnpm openapi

# ---------- golden ----------
golden-update:
    cd backend && uv run pytest tests/golden --update-golden

# ---------- docker ----------
up:
    docker compose up --build -d
    @echo "http://localhost:8000"

down:
    docker compose down

logs:
    docker compose logs -f
