/* Э5 «Абстенция и рабочий режим» (FR-5.1..5.4): RiskCurve + слайдер τ + рабочая точка. */

import { useState } from "react";
import { useSearchParams } from "react-router";
import RiskCurve from "../charts/RiskCurve";
import { api, useApi } from "../api/hooks";
import ErrorBox from "../ErrorBox";

const DECODER_LABELS: Record<string, string> = {
  csp_lda: "CSP+LDA",
  fbcsp_svm: "FBCSP+SVM",
  mdm: "MDM",
  ts_lr: "TS+LR",
};

const AXIS_LABELS: Record<string, string> = {
  baseline: "чистый сигнал",
  a1: "шум A1",
  a2: "каналы A2",
  a3: "дрейф A3",
  a4: "пакеты A4",
  a5: "квантование A5",
};

export default function AbstainPage() {
  const [params] = useSearchParams();
  const runId = params.get("run") ?? "";
  const [decoder, setDecoder] = useState("ts_lr");
  const [tau, setTau] = useState(0.75);
  const [commandsPerMin] = useState(20); // допущение из ТЗ FR-5.2: параметр конфига

  const runs = useApi(api.runs, []);
  const effectiveRun = runId || runs.data?.default_run || "";
  const abstain = useApi(() => api.abstain(effectiveRun), [effectiveRun]);

  const points =
    abstain.data?.series?.[`${decoder}|baseline|-1.0`]?.points ?? [];
  const wp =
    abstain.data?.series?.[`${decoder}|baseline|-1.0`]?.working_point ?? null;
  const current = points.find((p) => Math.abs(p.tau - tau) < 0.001) ?? null;

  const curves = (["baseline", "a1", "a2", "a3", "a4"] as const)
    .map((ax, i) => {
      const key = `${decoder}|${ax}|${ax === "baseline" ? -1.0 : ([0, 25, 1.0, 250][i] ?? 0)}`;
      const s = abstain.data?.series?.[key];
      if (!s) return null;
      return {
        name: AXIS_LABELS[ax],
        coverage: s.points.map((p) => p.coverage),
        risk: s.points.map((p) => p.risk),
        current: current ? undefined : undefined,
      };
    })
    .filter((c): c is NonNullable<typeof c> => c !== null);

  if (runs.loading || abstain.loading)
    return <div className="skeleton" style={{ height: 160 }} />;
  if (runs.error)
    return <ErrorBox message={runs.error} onRetry={runs.reload} />;
  if (abstain.error) return <ErrorBox message={abstain.error} />;

  return (
    <div className="stack">
      <div className="card">
        <div className="row">
          <h1 style={{ flex: "1 1 auto", margin: 0 }}>
            Абстенция и рабочий режим
          </h1>
          <label>
            Декодер{" "}
            <select
              value={decoder}
              onChange={(e) => setDecoder(e.target.value)}
            >
              {Object.entries(DECODER_LABELS).map(([id, l]) => (
                <option key={id} value={id}>
                  {l}
                </option>
              ))}
            </select>
          </label>
        </div>
        <p className="muted">
          Триал принимается, если max(p) ≥ τ: coverage — доля принятых триалов,
          risk — доля ошибок среди принятых. Рабочая точка: максимум покрытия
          при риске ≤ 5%.
        </p>
        <div className="row">
          <label style={{ flex: "1 1 300px" }}>
            τ = <b>{tau.toFixed(2)}</b>
            <input
              type="range"
              min={0.3}
              max={0.95}
              step={0.05}
              value={tau}
              onChange={(e) => setTau(Number(e.target.value))}
              style={{ width: "100%" }}
            />
          </label>
        </div>
      </div>

      <div className="card">
        <RiskCurve
          curves={curves.map((c) => ({ ...c, current: undefined }))}
          highlight={
            current
              ? {
                  coverage: current.coverage,
                  risk: current.risk,
                  tau: current.tau,
                }
              : undefined
          }
          title="Кривая coverage-risk по уровням деградации"
        />
      </div>

      <div className="row">
        <div className="card" style={{ flex: "1 1 260px" }}>
          <div className="stat-label">Текущий порог τ = {tau.toFixed(2)}</div>
          <div className="stat">
            {current ? `${(current.coverage * 100).toFixed(0)}%` : "—"}
          </div>
          <div className="muted">
            coverage; риск{" "}
            {current ? `${(current.risk * 100).toFixed(1)}%` : "—"}; ≈
            {current ? (current.coverage * commandsPerMin).toFixed(0) : "—"}{" "}
            команд/мин
          </div>
        </div>
        <div className="card" style={{ flex: "1 1 260px" }}>
          <div className="stat-label">Рабочая точка (риск ≤ 5%)</div>
          <div className="stat">
            {wp ? `${(wp.coverage * 100).toFixed(0)}%` : "—"}
          </div>
          <div className="muted">
            {wp
              ? `coverage при τ = ${wp.tau.toFixed(2)}, риск ${(wp.risk * 100).toFixed(1)}%, ≈${(wp.coverage * commandsPerMin).toFixed(0)} команд/мин`
              : "точка не достигнута ни при одном τ"}
          </div>
        </div>
        <div className="card" style={{ flex: "1 1 260px" }}>
          <div className="stat-label">Смена декодера vs абстенция</div>
          <table className="data">
            <thead>
              <tr>
                <th>декодер</th>
                <th>coverage @ 5% риска</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(DECODER_LABELS).map(([id, l]) => {
                const w =
                  abstain.data?.series?.[`${id}|baseline|-1.0`]?.working_point;
                return (
                  <tr key={id}>
                    <td>{l}</td>
                    <td>{w ? `${(w.coverage * 100).toFixed(0)}%` : "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <p className="muted">
            Если у лучшего по coverage декодера рабочая точка выше, чем у
            точного — смена декодера дешевле; если нет — абстенция дешевле
            ошибки (главный вывод ТЗ §2.4).
          </p>
        </div>
      </div>
    </div>
  );
}
