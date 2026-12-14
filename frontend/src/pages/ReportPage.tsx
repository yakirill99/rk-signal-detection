/* Э6 «Отчёт и артефакты» (FR-6.1..6.4): текст отчёта, графики, скачивание, воспроизведение. */

import { useSearchParams } from "react-router";
import { api, useApi } from "../api/hooks";
import ErrorBox from "../ErrorBox";

export default function ReportPage() {
  const [params] = useSearchParams();
  const runId = params.get("run") ?? "";
  const runs = useApi(api.runs, []);
  const effectiveRun = runId || runs.data?.default_run || "";
  const summary = useApi(() => api.summary(effectiveRun), [effectiveRun]);

  const download = (name: string, data: unknown) => {
    const blob = new Blob([JSON.stringify(data, null, 2)], {
      type: "application/json",
    });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = name;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  if (runs.loading || summary.loading)
    return <div className="skeleton" style={{ height: 160 }} />;
  if (runs.error)
    return <ErrorBox message={runs.error} onRetry={runs.reload} />;
  if (summary.error) return <ErrorBox message={summary.error} />;

  return (
    <div className="stack">
      <div className="card">
        <h1>Отчёт и артефакты</h1>
        <p className="muted">
          Полный текст работы — в <code>docs/ОТЧЁТ.md</code> и DOCX/PDF в корне
          репозитория. Ниже — как воспроизвести цифры этого демо и скачать
          артефакты прогона.
        </p>
      </div>

      <div className="card">
        <h2>Как воспроизвести</h2>
        <pre
          style={{
            background: "var(--bg)",
            padding: 12,
            borderRadius: 8,
            overflowX: "auto",
          }}
        >
          {`# 1. склонировать и поставить инструменты
git clone <repo> && cd mi-degradation-lab && just tools

# 2. подготовить данные (один раз, нужен интернет)
just data

# 3. посчитать прогон и поднять демо
just run && just up   # http://localhost:8000`}
        </pre>
        <p className="muted">
          Прогон детерминирован seed=42: повторный запуск даёт те же числа
          (golden-тест проверяет совпадение до 1e-6). Версии пакетов — в
          манифесте артефактов.
        </p>
      </div>

      <div className="card">
        <h2>Артефакты прогона</h2>
        <div className="row">
          <button
            onClick={() =>
              api
                .exportJson(effectiveRun)
                .then((d) => download(`${effectiveRun}_export.json`, d))
            }
          >
            Скачать JSON (конфиг + сводка)
          </button>
          <button
            onClick={() =>
              api
                .summary(effectiveRun)
                .then((d) => download(`${effectiveRun}_summary.json`, d))
            }
          >
            Скачать сводку метрик
          </button>
          <button
            onClick={() =>
              api
                .curves(effectiveRun)
                .then((d) => download(`${effectiveRun}_curves.json`, d))
            }
          >
            Скачать кривые (CSV-исходник)
          </button>
        </div>
        <p className="muted">
          Все цифры демо берутся из артефактов коммит-нутого прогона{" "}
          <code>{effectiveRun || "demo-seed42"}</code>; они же используются в
          отчёте.
        </p>
      </div>

      <div className="card">
        <h2>Сводка по декодерам (baseline)</h2>
        <table className="data">
          <thead>
            <tr>
              <th>декодер</th>
              <th>accuracy (медиана)</th>
              <th>kappa (медиана)</th>
              <th>n</th>
            </tr>
          </thead>
          <tbody>
            {["csp_lda", "fbcsp_svm", "mdm", "ts_lr"].map((d) => {
              const e = summary.data?.entries?.[`${d}|baseline|-1.0`];
              return (
                <tr key={d}>
                  <td>{d}</td>
                  <td>
                    {e ? (e.accuracy_median * 100).toFixed(1) + "%" : "—"}
                  </td>
                  <td>{e ? e.kappa_median.toFixed(3) : "—"}</td>
                  <td>{e ? e.n_trials : "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="card">
        <h2>Ограничения работы</h2>
        <ul>
          <li>
            Измерения в поле излучения не проводились: это модель устойчивости
            на открытых данных.
          </li>
          <li>
            Два открытых датасета; перенос на другие записи не проверялся.
          </li>
          <li>
            Четыре классических декодера; нейросетевые архитектуры — вне
            обязательной части.
          </li>
          <li>
            Рабочая точка 5% риска — параметр, а не истина; кривая coverage-risk
            позволяет выбрать другой.
          </li>
        </ul>
      </div>
    </div>
  );
}
