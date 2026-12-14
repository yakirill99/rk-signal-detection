/* Э4 «Критические каналы» (FR-4.1..4.3): теплокарта + переключатель группы + топ-5. */

import { useMemo, useState } from "react";
import { useSearchParams } from "react-router";
import Heatmap from "../charts/Heatmap";
import { api, useApi } from "../api/hooks";
import ErrorBox from "../ErrorBox";

const GROUPS: Record<string, { label: string; test: (ch: string) => boolean }> =
  {
    all: { label: "все каналы", test: () => true },
    motor: {
      label: "моторная зона (C*)",
      test: (ch) =>
        /^C[PZ]?[0-9z]/i.test(ch) || /^C[0-9]/.test(ch) || ch.startsWith("C"),
    },
    frontal: { label: "лобные (F*)", test: (ch) => ch.startsWith("F") },
    parietal: { label: "теменные (P*)", test: (ch) => ch.startsWith("P") },
  };

export default function ChannelsPage() {
  const [params] = useSearchParams();
  const runId = params.get("run") ?? "";
  const [subject, setSubject] = useState("s01");
  const [group, setGroup] = useState("all");

  const runs = useApi(api.runs, []);
  const effectiveRun = runId || runs.data?.default_run || "";
  const channels = useApi(() => api.channels(effectiveRun), [effectiveRun]);

  const values = useMemo(() => {
    const per = channels.data?.per_subject?.[subject];
    if (!per || !("drops_pp" in per)) return {};
    const raw = (per as { drops_pp: Record<string, number> }).drops_pp;
    const g = GROUPS[group].test;
    return Object.fromEntries(Object.entries(raw).filter(([ch]) => g(ch)));
  }, [channels.data, subject, group]);

  if (runs.loading || channels.loading)
    return <div className="skeleton" style={{ height: 160 }} />;
  if (runs.error)
    return <ErrorBox message={runs.error} onRetry={runs.reload} />;
  if (channels.error) return <ErrorBox message={channels.error} />;

  const top5 = (channels.data?.top5 ?? []) as Array<{
    channel: string;
    drop_pp: number;
  }>;

  return (
    <div className="stack">
      <div className="card">
        <div className="row">
          <h1 style={{ flex: "1 1 auto", margin: 0 }}>Критические каналы</h1>
          <label>
            Испытуемый{" "}
            <select
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
            >
              {Object.keys(channels.data?.per_subject ?? {})
                .filter((k) => k !== "_meta")
                .map((s) => (
                  <option key={s}>{s}</option>
                ))}
            </select>
          </label>
          <label>
            Группа{" "}
            <select value={group} onChange={(e) => setGroup(e.target.value)}>
              {Object.entries(GROUPS).map(([id, g]) => (
                <option key={id} value={id}>
                  {g.label}
                </option>
              ))}
            </select>
          </label>
        </div>
        <p className="muted">
          Падение accuracy (п.п.) при поочерёдном обнулении каждого канала,
          декодер {channels.data?.decoder}. Ожидание из литературы — критичны
          C3/Cz/C4; факт см. в топ-5 ниже: если получилось иначе, это результат
          измерения, а не ошибка.
        </p>
      </div>
      <div className="card">
        <Heatmap
          values={values}
          title="Теплокарта важности каналов (падение accuracy, п.п.)"
        />
      </div>
      <div className="card">
        <h2>Топ-5 критичных каналов (медиана по испытуемым)</h2>
        <table className="data">
          <thead>
            <tr>
              <th>канал</th>
              <th>падение accuracy, п.п.</th>
            </tr>
          </thead>
          <tbody>
            {top5.map((t) => (
              <tr key={t.channel}>
                <td>{t.channel}</td>
                <td>{t.drop_pp.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
