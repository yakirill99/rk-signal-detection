/* Э1 «Обзор» (FR-1.1..1.3): задача в 5–6 предложениях, плашки чисел из API, оговорка. */

import { api, useApi } from "../api/hooks";
import ErrorBox from "../ErrorBox";

const DECODER_LABELS: Record<string, string> = {
  csp_lda: "CSP+LDA",
  fbcsp_svm: "FBCSP+SVM",
  mdm: "Riemann MDM",
  ts_lr: "TS+LR",
};

function baselineOf(
  summary: { entries: Record<string, { accuracy_median: number }> },
  decoder: string,
): number | null {
  const e = summary.entries[`${decoder}|baseline|-1.0`];
  return e ? e.accuracy_median : null;
}

function failureOf(summary: {
  failure_points: Record<string, Record<string, number | null>>;
}): string {
  const a1 = summary.failure_points["a1"];
  if (!a1) return "—";
  const vals = Object.entries(a1).filter(([, v]) => v !== null);
  if (!vals.length) return "нет в диапазоне уровней";
  return vals.map(([d, v]) => `${DECODER_LABELS[d] ?? d}: ${v} дБ`).join(", ");
}

export default function Overview() {
  const run = useApi(api.runs, []);
  const runId = run.data?.default_run ?? "";
  const summary = useApi(() => api.summary(runId), [runId]);
  const abstain = useApi(() => api.abstain(runId), [runId]);

  if (run.loading) return <div className="skeleton" style={{ height: 120 }} />;
  if (run.error) return <ErrorBox message={run.error} onRetry={run.reload} />;
  if (summary.loading)
    return <div className="skeleton" style={{ height: 120 }} />;
  if (summary.error) return <ErrorBox message={summary.error} />;

  const decoders = ["csp_lda", "fbcsp_svm", "mdm", "ts_lr"];
  const wp = abstain.data
    ? (() => {
        // лучшая рабочая точка по baseline ts_lr
        const s = abstain.data.series["ts_lr|baseline|-1.0"];
        return s?.working_point ?? null;
      })()
    : null;

  return (
    <div className="stack">
      <div className="card">
        <h1>Устойчивость декодера моторного воображения к деградации ЭЭГ</h1>
        <p>
          Моторное воображение (MI) — мысленное представление движения без его
          выполнения; по ЭЭГ можно определить, какое движение представляет
          человек, и отдать команду интерфейсу. Вне лаборатории сигнал ЭЭГ
          деградирует: шум усилителя и наводки, отказ электродов, дрейф базовой
          линии, потеря пакетов при передаче. Эта работа отвечает не на вопрос
          «какой классификатор точнее», а «при каком качестве сигнала декодер
          перестаёт работать и что делает система, чтобы не выдавать ошибочные
          команды».
        </p>
        <p>
          Четыре классических декодера (CSP+LDA, FBCSP+SVM, римановы MDM и
          TS+LR) прогоняются по четырём осям повреждения сигнала на открытых
          данных BCI Competition IV-2a. Для каждой оси строится кривая
          деградации с доверительными интервалами, ищется точка отказа и рабочая
          точка абстенции — отказ от команды, когда уверенность декодера ниже
          порога. Все числа на экранах берутся из предпосчитанных артефактов
          прогона, ничего не считается в браузере.
        </p>
      </div>

      <div className="row">
        {decoders.map((d) => {
          const acc = baselineOf(summary.data!, d);
          return (
            <div className="card" key={d} style={{ flex: "1 1 160px" }}>
              <div className="stat-label">{DECODER_LABELS[d] ?? d}</div>
              <div className="stat">
                {acc === null ? "—" : `${(acc * 100).toFixed(1)}%`}
              </div>
              <div className="muted">
                baseline accuracy (медиана, 9 испытуемых)
              </div>
            </div>
          );
        })}
      </div>

      <div className="row">
        <div className="card" style={{ flex: "1 1 260px" }}>
          <div className="stat-label">Точка отказа по шуму (A1)</div>
          <div className="stat">{failureOf(summary.data!)}</div>
          <div className="muted">
            минимальный SNR в полосе 8–30 Гц, при котором медианная accuracy
            падает ниже baseline − 15 п.п.
          </div>
        </div>
        <div className="card" style={{ flex: "1 1 260px" }}>
          <div className="stat-label">Рабочая точка абстенции</div>
          <div className="stat">
            {wp ? `${(wp.coverage * 100).toFixed(0)}%` : "—"}
          </div>
          <div className="muted">
            {wp
              ? `покрытие при риске ≤ 5% (τ = ${wp.tau.toFixed(2)}, риск ${(wp.risk * 100).toFixed(1)}%)`
              : "в этом прогоне точка не достигнута"}
          </div>
        </div>
      </div>

      <div className="card">
        <h2>Связь с направлением</h2>
        <p className="muted">
          ЭЭГ-интерфейс в ядерном контуре работает в условиях, где качество
          регистрации хуже лабораторного: экранирование, длинные линии,
          вибрация, деградация электроники. Числа этой работы — вход в
          требования к системе регистрации. Это модель устойчивости алгоритма на
          открытых данных, а не измерение в поле излучения; подробнее — раздел
          «Связь с тематикой» на экране <a href="/report">Отчёт</a>.
        </p>
      </div>
    </div>
  );
}
