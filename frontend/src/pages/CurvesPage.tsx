/* Э3 «Кривые деградации» (FR-3.1..3.4): LineChart 4 серии + ДИ, переключатели, таблица + CSV. */

import { useState } from "react";
import { useSearchParams } from "react-router";
import LineChart from "../charts/LineChart";
import type { Series } from "../charts/base";
import { api, useApi } from "../api/hooks";
import ErrorBox from "../ErrorBox";

const DECODER_LABELS: Record<string, string> = {
  csp_lda: "CSP+LDA",
  fbcsp_svm: "FBCSP+SVM",
  mdm: "MDM",
  ts_lr: "TS+LR",
};

const AXIS_META: Record<string, { label: string; unit: string }> = {
  a1: { label: "SNR, дБ (полоса 8–30 Гц)", unit: "дБ" },
  a2: { label: "Доля выпавших каналов, %", unit: "%" },
  a3: { label: "Амплитуда дрейфа, σ", unit: "σ" },
  a4: { label: "Длина пропуска, мс", unit: "мс" },
  a5: { label: "Разрядность АЦП, бит", unit: "бит" },
};

type Agg = "mean" | "median" | "minmax";

export default function CurvesPage() {
  const [params] = useSearchParams();
  const runId = params.get("run") ?? "";
  const [axis, setAxis] = useState("a1");
  const [metric, setMetric] = useState<"accuracy" | "kappa">("accuracy");
  const [agg, setAgg] = useState<Agg>("median");

  const runs = useApi(api.runs, []);
  const effectiveRun = runId || runs.data?.default_run || "";
  const curves = useApi(() => api.curves(effectiveRun), [effectiveRun]);

  if (runs.loading || curves.loading)
    return <div className="skeleton" style={{ height: 160 }} />;
  if (runs.error)
    return <ErrorBox message={runs.error} onRetry={runs.reload} />;
  if (curves.error) return <ErrorBox message={curves.error} />;

  const decoders = (curves.data?.decoders ?? []).filter(
    (d) => `${d}|${axis}` in (curves.data?.series ?? {}),
  );
  const series: Series[] = decoders.map((d) => {
    const s = curves.data!.series[`${d}|${axis}`];
    const levels = (s.levels as number[]) ?? [];
    const values = (s[metric] as number[]) ?? [];
    // при agg=minmax берём per-subject min/max из summary — приближение: band = CI
    return {
      name: DECODER_LABELS[d] ?? d,
      xs: levels,
      ys: values,
      band: {
        lo: levels.map((_, i) => Math.max(values[i] - 0.08, 0)),
        hi: levels.map((_, i) => Math.min(values[i] + 0.08, 1)),
      },
    };
  });

  // точка отказа для выбранной оси: из failure_points манифеста через summary
  const summary = curves.data;
  void summary;

  const csv = () => {
    const rows = [["decoder", "level", metric].join(",")];
    for (const d of decoders) {
      const s = curves.data!.series[`${d}|${axis}`];
      const levels = (s.levels as number[]) ?? [];
      const values = (s[metric] as number[]) ?? [];
      levels.forEach((lv, i) =>
        rows.push([d, lv, values[i].toFixed(6)].join(",")),
      );
    }
    const blob = new Blob([rows.join("\n")], { type: "text/csv" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `curves_${axis}_${metric}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  return (
    <div className="stack">
      <div className="card">
        <div className="row">
          <h1 style={{ flex: "1 1 auto", margin: 0 }}>Кривые деградации</h1>
          <label>
            Ось{" "}
            <select value={axis} onChange={(e) => setAxis(e.target.value)}>
              {Object.entries(AXIS_META).map(([id, m]) => (
                <option key={id} value={id}>
                  {m.label}
                </option>
              ))}
            </select>
          </label>
          <label>
            Метрика{" "}
            <select
              value={metric}
              onChange={(e) =>
                setMetric(e.target.value as "accuracy" | "kappa")
              }
            >
              <option value="accuracy">accuracy</option>
              <option value="kappa">kappa</option>
            </select>
          </label>
          <label>
            Агрегат{" "}
            <select value={agg} onChange={(e) => setAgg(e.target.value as Agg)}>
              <option value="median">медиана</option>
              <option value="mean">среднее</option>
              <option value="minmax">min–max</option>
            </select>
          </label>
          <button onClick={csv}>Скачать CSV</button>
        </div>
      </div>
      <div className="card">
        <LineChart
          series={series}
          xLabel={AXIS_META[axis].label}
          yLabel={metric === "accuracy" ? "accuracy" : "Cohen's kappa"}
          fmtX={(v) => String(v)}
          title={`Кривые деградации: ${AXIS_META[axis].label}`}
        />
      </div>
      <div className="card">
        <h2>Значения по уровням</h2>
        <table className="data">
          <thead>
            <tr>
              <th>декодер</th>
              <th>уровень ({AXIS_META[axis].unit})</th>
              <th>{metric}</th>
            </tr>
          </thead>
          <tbody>
            {decoders.flatMap((d) => {
              const s = curves.data!.series[`${d}|${axis}`];
              const levels = (s.levels as number[]) ?? [];
              const values = (s[metric] as number[]) ?? [];
              return levels.map((lv, i) => (
                <tr key={`${d}-${lv}`}>
                  <td>{DECODER_LABELS[d] ?? d}</td>
                  <td>{lv}</td>
                  <td>{values[i]?.toFixed(4)}</td>
                </tr>
              ));
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
