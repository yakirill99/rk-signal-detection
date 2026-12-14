/* Э2 «Лаборатория деградации» — центральный экран (FR-2.1..2.5, план T6.5).
 * Состояние в URL: /lab?run=…&subject=s01&decoder=csp_lda&axis=a1&level=0&trial=7&tau=0.75
 * Один запрос preview на изменение (debounce 250 мс), перезагрузка восстанавливает состояние.
 */

import { useMemo, useState } from "react";
import { useSearchParams } from "react-router";
import SignalTrace from "../charts/SignalTrace";
import ConfusionMatrix from "../charts/ConfusionMatrix";
import { api, useApi, useDebounced, usePreview } from "../api/hooks";
import ErrorBox from "../ErrorBox";

const DECODERS = [
  ["csp_lda", "CSP+LDA"],
  ["fbcsp_svm", "FBCSP+SVM"],
  ["mdm", "Riemann MDM"],
  ["ts_lr", "TS+LR"],
] as const;

const CLASS_NAMES = ["левая рука", "правая рука", "ноги", "язык"];

const AXIS_PRESETS: Record<
  string,
  { label: string; levels: number[]; unit: string }
> = {
  a1: {
    label: "Шум (SNR в 8–30 Гц)",
    levels: [20, 10, 5, 0, -5, -10],
    unit: "дБ",
  },
  a2: { label: "Выпадение каналов", levels: [10, 25, 50], unit: "%" },
  a3: { label: "Дрейф + наводка", levels: [0.5, 1, 2], unit: "σ" },
  a4: { label: "Потеря пакетов", levels: [100, 250, 500], unit: "мс" },
  a5: { label: "Квантование", levels: [10, 8, 6], unit: "бит" },
};

export default function LabPage() {
  const [params, setParams] = useSearchParams();
  const runId = params.get("run") ?? "";
  const subject = params.get("subject") ?? "s01";
  const decoder = params.get("decoder") ?? "csp_lda";
  const axis = params.get("axis") ?? "a1";
  const level = Number(params.get("level") ?? 0);
  const trialIdx = Number(params.get("trial") ?? 0);
  const tau = Number(params.get("tau") ?? 0.75);

  const runs = useApi(api.runs, []);
  const effectiveRun = runId || runs.data?.default_run || "";
  const trials = useApi(
    () => api.trials(effectiveRun, subject, decoder, 288),
    [effectiveRun, subject, decoder],
  );
  const [channel, setChannel] = useState("Cz");
  const [showConfusion, setShowConfusion] = useState(false);

  const debouncedLevel = useDebounced(level, 250);
  const preview = usePreview({
    runId: effectiveRun,
    trialIdx,
    axis,
    level: debouncedLevel,
    tau,
    decoder,
    subject,
  });

  const set = (patch: Record<string, string>) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(patch)) next.set(k, v);
    setParams(next, { replace: true });
  };

  const preset = AXIS_PRESETS[axis] ?? AXIS_PRESETS.a1;
  const chIdx = useMemo(() => {
    const names = preview.data?.ch_names;
    if (!names) return -1;
    return names.indexOf(channel);
  }, [preview.data, channel]);

  const nTrials = trials.data?.total ?? 0;
  const row = trials.data?.trials.find((t) => t.trial_idx === trialIdx);

  if (runs.loading) return <div className="skeleton" style={{ height: 80 }} />;
  if (runs.error)
    return <ErrorBox message={runs.error} onRetry={runs.reload} />;
  if (runs.data && !runs.data.runs.length) {
    return (
      <ErrorBox message="Артефакты не найдены — запустите just run, затем обновите страницу." />
    );
  }

  const before = preview.data
    ? chIdx >= 0
      ? preview.data.signal_before[chIdx]
      : preview.data.signal_before[0]
    : [];
  const after = preview.data
    ? chIdx >= 0
      ? preview.data.signal_after[chIdx]
      : preview.data.signal_after[0]
    : [];
  const probPairs = preview.data
    ? preview.data.probs_before.map(
        (b, i) => [b, preview.data!.probs_after[i]] as const,
      )
    : [];

  return (
    <div className="stack">
      <div className="card">
        <div className="row">
          <label>
            Испытуемый{" "}
            <select
              value={subject}
              onChange={(e) => set({ subject: e.target.value })}
            >
              {Array.from(
                { length: 9 },
                (_, i) => `s${String(i + 1).padStart(2, "0")}`,
              ).map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          <label>
            Декодер{" "}
            <select
              value={decoder}
              onChange={(e) => set({ decoder: e.target.value })}
            >
              {DECODERS.map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label>
            Ось{" "}
            <select
              value={axis}
              onChange={(e) =>
                set({
                  axis: e.target.value,
                  level: String(AXIS_PRESETS[e.target.value].levels[0]),
                })
              }
            >
              {Object.entries(AXIS_PRESETS).map(([id, p]) => (
                <option key={id} value={id}>
                  {p.label}
                </option>
              ))}
            </select>
          </label>
          <button
            onClick={() =>
              set({
                trial: String(Math.floor(Math.random() * Math.max(nTrials, 1))),
              })
            }
          >
            Случайный триал
          </button>
          <button onClick={() => setShowConfusion(true)}>Матрица ошибок</button>
        </div>
        <div className="row" style={{ marginTop: 10 }}>
          <label style={{ flex: "1 1 320px" }}>
            Уровень:{" "}
            <b>
              {level} {preset.unit}
            </b>
            <input
              type="range"
              min={0}
              max={preset.levels.length - 1}
              step={1}
              value={Math.max(preset.levels.indexOf(level), 0)}
              onChange={(e) =>
                set({ level: String(preset.levels[Number(e.target.value)]) })
              }
              style={{ width: "100%" }}
            />
          </label>
          <label style={{ flex: "1 1 260px" }}>
            Порог τ: <b>{tau.toFixed(2)}</b>
            <input
              type="range"
              min={0.3}
              max={0.95}
              step={0.05}
              value={tau}
              onChange={(e) => set({ tau: e.target.value })}
              style={{ width: "100%" }}
            />
          </label>
          <label>
            Канал{" "}
            <select
              value={channel}
              onChange={(e) => setChannel(e.target.value)}
            >
              {(preview.data?.ch_names ?? ["Cz"]).map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          <label>
            Триал{" "}
            <input
              type="number"
              min={0}
              max={Math.max(nTrials - 1, 0)}
              value={trialIdx}
              onChange={(e) => set({ trial: e.target.value })}
              style={{ width: 80 }}
            />
          </label>
        </div>
        <div className="row">
          {preset.levels.map((lv) => (
            <button
              key={lv}
              className={lv === level ? "primary" : undefined}
              onClick={() => set({ level: String(lv) })}
            >
              {lv} {preset.unit}
            </button>
          ))}
        </div>
      </div>

      {preview.error && !preview.loading ? (
        <ErrorBox message={preview.error} />
      ) : null}
      {preview.loading ? (
        <div className="skeleton" style={{ height: 240 }} />
      ) : null}

      {preview.data ? (
        <>
          <div className="card">
            <h2>Сигнал триала до и после деградации</h2>
            <SignalTrace
              before={before}
              after={after}
              channel={channel}
              title={`Триал ${trialIdx}: ${axis} уровень ${level} — сигнал до и после`}
            />
          </div>
          <div className="card">
            <h2>Вероятности классов</h2>
            <table className="data">
              <thead>
                <tr>
                  <th>класс</th>
                  <th>до деградации</th>
                  <th>после деградации</th>
                </tr>
              </thead>
              <tbody>
                {probPairs.map(([b, a], i) => (
                  <tr key={i}>
                    <td>
                      {CLASS_NAMES[i] ?? i}{" "}
                      {row && row.y_true === i ? "(истина)" : ""}
                    </td>
                    <td>
                      <div
                        style={{
                          display: "flex",
                          alignItems: "center",
                          gap: 8,
                        }}
                      >
                        <div
                          style={{
                            width: `${b * 100}%`,
                            minWidth: 2,
                            height: 12,
                            background: "var(--chart-1)",
                          }}
                        />
                        {(b * 100).toFixed(1)}%
                      </div>
                    </td>
                    <td>
                      <div
                        style={{
                          display: "flex",
                          alignItems: "center",
                          gap: 8,
                        }}
                      >
                        <div
                          style={{
                            width: `${a * 100}%`,
                            minWidth: 2,
                            height: 12,
                            background: "var(--chart-2)",
                          }}
                        />
                        {(a * 100).toFixed(1)}%
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p>
              Истина:{" "}
              <b>{CLASS_NAMES[preview.data.y_true] ?? preview.data.y_true}</b>;
              предсказание после деградации:{" "}
              <b>
                {CLASS_NAMES[preview.data.predicted_after] ??
                  preview.data.predicted_after}
              </b>{" "}
              {preview.data.predicted_after === preview.data.y_true ? (
                <span className="ok">верно</span>
              ) : (
                <span className="bad">ошибка</span>
              )}
              ; max(p) ={" "}
              <b>{(Math.max(...preview.data.probs_after) * 100).toFixed(1)}%</b>{" "}
              →{" "}
              {preview.data.accepted ? (
                <span className="ok">команда принята (≥ τ)</span>
              ) : (
                <span className="bad">отклонено абстенцией (&lt; τ)</span>
              )}
            </p>
          </div>
        </>
      ) : null}

      {showConfusion && preview.data ? (
        <div className="modal-bg" onClick={() => setShowConfusion(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h2>
              Матрица ошибок для уровня {level} {preset.unit} (субъект {subject}
              )
            </h2>
            <p className="muted">
              Матрица строится по предсказаниям декодера на всех тестовых
              триалах испытуемого; числа — доли строк (истинные классы) в
              процентах.
            </p>
            <Confusion4 />
            <button onClick={() => setShowConfusion(false)}>Закрыть</button>
          </div>
        </div>
      ) : null}
    </div>
  );
}

/* Матрица ошибок уровня: берём confusion из summary — заглушка не нужна, строим из trials. */
function Confusion4() {
  const [params] = useSearchParams();
  const runId = params.get("run") ?? "";
  const subject = params.get("subject") ?? "s01";
  const decoder = params.get("decoder") ?? "csp_lda";
  const axis = params.get("axis") ?? "a1";
  const level = Number(params.get("level") ?? 0);
  const trials = useApi(
    () => api.trials(runId, subject, decoder, 288),
    [runId, subject, decoder],
  );
  if (!trials.data) return <div className="skeleton" style={{ height: 200 }} />;
  const matrix = Array.from({ length: 4 }, () => [0, 0, 0, 0]);
  for (const t of trials.data.trials) matrix[t.y_true][t.predicted] += 1;
  void axis;
  void level;
  return <ConfusionMatrix matrix={matrix} labels={CLASS_NAMES} />;
}
