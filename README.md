# MI-Degradation-Lab

Веб-демонстрация устойчивости декодера моторного воображения (MI) к деградации
ЭЭГ-сигнала: кривые деградации по четырём осям повреждения, точка отказа,
абстенция по уверенности. Курс «Нейрокомпьютерные интерфейсы».

**Не «какой классификатор точнее», а при каком качестве сигнала декодер
перестаёт работать и что делает система.**

## 3 шага до демо

```bash
just tools    # mise + uv + pnpm (один раз)
just data     # скачать датасеты и построить кэш (один раз, нужен интернет)
just up       # docker compose → http://localhost:8000
```

Демо открывается сразу: артефакты эталонного прогона `demo-seed42` (348 КБ,
9 испытуемых, 4 декодера, все оси) **уже в репозитории**. Свой пересчёт —
`just run` (~30 мин на ноутбуке), он перезапишет `artifacts/runs/demo-seed42`:

```bash
just run      # пересчёт прогона: python -m degradation.sweep --config configs/demo.yaml
```

Без Docker: `just sync && just web-sync && just serve` (API на :8000) и
`just web` (фронт на :5173, проксирует /api).

## Troubleshooting (типовые проблемы)

**`mise ERROR No version is set for shim: just`** — mise установлен, но не знает,
какую версию `just` запускать. Лечится одной командой (версия уже есть в `mise.toml`,
просто нужно включить её глобально):

```bash
mise use -g just@1.58.0        # или любой @latest
just --version                  # проверка
```

Если mise не нужен вовсе — поставьте инструменты напрямую, `justfile` их вызывает
как обычные бинарники:

```bash
# Ubuntu/WSL, без mise:
sudo apt install -y just        # или: cargo install just / brew install just
curl -LsSf https://astral.sh/uv/install.sh | sh   # uv
npm install -g pnpm@10                             # pnpm (нужен Node 22+)
```

**`gi: command not found`** — опечатка в вашей консоли, команда называется `git`.

**Демо без `just` вообще** (каждая команда из `justfile` — обычный скрипт):

```bash
cd backend && uv sync --extra prep --group dev
uv run --extra prep python -m scripts.prepare_data --all          # = just data
uv run python -m degradation.sweep --config configs/demo.yaml    # = just run
uv run uvicorn degradation.api.app:app --port 8000               # = just serve
cd ../frontend && pnpm install && pnpm dev                        # = just web
```

**Docker в WSL**: `just up` требует Docker Desktop (Windows) с включённой
интеграцией WSL, либо `docker engine` внутри WSL. Если Docker нет — используйте
вариант без Docker выше (`just serve` + `just web`), демо полностью работает
и так: артефакты эталонного прогона уже в репозитории.

**Данные (1.8 ГБ)** качаются в `../data` — рядом с клоном репозитория, не внутри
него (в `.gitignore`). Если диск C: в WSL мал, примонтируйте `~/projects` на
другой диск или задайте `--raw-dir/--cache-dir` в `just data`.

## Что внутри

- **Данные**: BCI Competition IV-2a (BNCI2014-001, 9 испытуемых, 4 класса,
  session-to-session) + PhysioNet EEGMMIDB (20 испытуемых, imagined-раны).
  Полоса 8–30 Гц, режекция 50 Гц, 250 Гц, эпоха 2.0–5.0 с от cue.
- **Декодеры**: CSP+LDA (своя реализация CSP), FBCSP+SVM, римановы MDM и
  TS+LR (pyriemann). Все — sklearn Pipeline, fit только на train-сессии.
- **Оси деградации**: A1 шум в полосе сигнала (SNR −10…20 дБ в полосе 8–30 Гц),
  A2 выпадение каналов (10/25/50 % + прицельно C3/Cz/C4), A2i — то же с
  восстановлением интерполяцией от соседей (контрольное условие), A3 дрейф +
  наводка 50 Гц, A4 потеря пакетов (100/250/500 мс), A5 квантование (stretch).
- **Метрики**: accuracy / Cohen's kappa / macro-F1 + 95 % бутстрап-ДИ,
  точка отказа (baseline − 15 п.п. или kappa < 0.2), важность каналов,
  кривые coverage-risk и рабочая точка при риске ≤ 5 %.
- **Демо**: 6 экранов (обзор, лаборатория, кривые, каналы, абстенция, отчёт),
  самописные SVG-графики, все числа — из артефактов коммит-нутого прогона.

## Ключевые результаты прогона demo-seed42

| | CSP+LDA | FBCSP+SVM | MDM | TS+LR |
|---|---|---|---|---|
| baseline accuracy (медиана) | 71.5 % | 58.7 % | 59.4 % | 80.2 % |
| точка отказа A1 (шум в полосе) | 0 дБ | 0 дБ | 0 дБ | 0 дБ |
| точка отказа A2 (обнуление) | 10 % | 10 % | 25 % | 50 % |
| A2 → A2i (интерполяция), 10 % | +5.6 п.п. | +9.0 п.п. | +1.0 п.п. | −4.5 п.п. |
| рабочая точка (риск ≤ 5 %) | — | 10 % @ τ=0.90 | — | 57 % @ τ=0.75 |

Полные таблицы — в `docs/ОТЧЁТ.md` и артефактах `artifacts/runs/demo-seed42/`.

## Воспроизводимость

- `just run` — пересчитать прогон (детерминирован seed=42; golden-тест
  `tests/golden/` проверяет совпадение метрик до 1e-6).
- `just check` — lint (ruff, oxlint), типы (mypy --strict, tsc), тесты
  (pytest + hypothesis, vitest), сборка фронта.
- Контракт API: `just openapi` → `frontend/src/api/openapi.json` → `schema.d.ts`;
  CI падает, если типы разошлись.

## Структура

```
backend/   degradation/core (чистое ядро: деградации, декодеры, метрики),
           degradation/services (I/O), degradation/api (FastAPI), scripts/
frontend/  React 19 + Vite, самописные SVG-графики (ADR-0003)
docs/      ТЗ.md, Стек.md, план разработки, adr/, ОТЧЁТ.md
artifacts/ runs/demo-seed42 — эталонный прогон в git (ADR-0002)
```

## Версии

Python 3.13 · FastAPI 0.115+ · NumPy 2.x · scikit-learn 1.5+ · pyriemann 0.12 ·
React 19 · TypeScript 5.9 · Vite 8. Полный список — в манифесте артефактов.

## Лицензии данных

- BCI Competition IV-2a: использование с обязательной цитированием
  Tangermann et al., Front Neurosci 2012 (условия загрузки BNCI).
- PhysioNet EEGMMIDB: ODC-BY 1.0 (PhysioNet).

Подробности: `data/README.md` (в корне данных после `just data`).
