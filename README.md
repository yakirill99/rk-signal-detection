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

Без Docker: `just sync && just web-sync && just serve` (API на :8000) и
`just web` (фронт на :5173, проксирует /api).

## Что внутри

- **Данные**: BCI Competition IV-2a (BNCI2014-001, 9 испытуемых, 4 класса,
  session-to-session) + PhysioNet EEGMMIDB (20 испытуемых, imagined-раны).
  Полоса 8–30 Гц, режекция 50 Гц, 250 Гц, эпоха 2.0–5.0 с от cue.
- **Декодеры**: CSP+LDA (своя реализация CSP), FBCSP+SVM, римановы MDM и
  TS+LR (pyriemann). Все — sklearn Pipeline, fit только на train-сессии.
- **Оси деградации**: A1 шум (SNR −10…20 дБ в полосе 8–30 Гц), A2 выпадение
  каналов (10/25/50 % + прицельно C3/Cz/C4), A3 дрейф + наводка 50 Гц,
  A4 потеря пакетов (100/250/500 мс), A5 квантование (stretch).
- **Метрики**: accuracy / Cohen's kappa / macro-F1 + 95 % бутстрап-ДИ,
  точка отказа (baseline − 15 п.п. или kappa < 0.2), важность каналов,
  кривые coverage-risk и рабочая точка при риске ≤ 5 %.
- **Демо**: 6 экранов (обзор, лаборатория, кривые, каналы, абстенция, отчёт),
  самописные SVG-графики, все числа — из артефактов коммит-нутого прогона.

## Ключевые результаты прогона demo-seed42

| | CSP+LDA | FBCSP+SVM | MDM | TS+LR |
|---|---|---|---|---|
| baseline accuracy (медиана) | 71.5 % | 59.0 % | 59.4 % | 80.2 % |
| точка отказа A1 (шум) | 0 дБ | 0 дБ | 0 дБ | 0 дБ |
| рабочая точка (риск ≤ 5 %) | — | 18 % @ τ=0.85 | — | 57 % @ τ=0.75 |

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
