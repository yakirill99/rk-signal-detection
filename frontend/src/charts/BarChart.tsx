/* BarChart: горизонтальные/вертикальные бары (точность по декодерам, Э1). */

import { CHART_COLORS, ChartFrame, niceTicks } from "./base";

export type BarChartProps = {
  items: Array<{ label: string; value: number }>;
  title?: string;
  fmt?: (v: number) => string;
  /** делаем бары вертикальными при false */
  horizontal?: boolean;
};

export default function BarChart({
  items,
  title = "Столбцы",
  fmt = (v) => v.toFixed(3),
  horizontal = true,
}: BarChartProps) {
  const W = 640;
  const H = Math.max(40 + items.length * 34, 140);
  const pad = { l: 130, r: 60, t: 12, b: 24 };
  const maxV = Math.max(...items.map((i) => i.value), 0.001);
  const ticks = niceTicks(0, maxV, 4);
  const scale = (v: number) =>
    (v / (ticks[ticks.length - 1] || 1)) * (W - pad.l - pad.r);

  return (
    <ChartFrame width={W} height={H} title={title}>
      {horizontal ? (
        <>
          {ticks.map((t) => (
            <line
              key={t}
              x1={pad.l + scale(t)}
              x2={pad.l + scale(t)}
              y1={pad.t}
              y2={H - pad.b}
              stroke="var(--border)"
            />
          ))}
          {items.map((it, i) => {
            const y = pad.t + i * 34;
            return (
              <g key={it.label}>
                <text
                  x={pad.l - 8}
                  y={y + 14}
                  fontSize={12}
                  fill="var(--muted)"
                  textAnchor="end"
                >
                  {it.label}
                </text>
                <rect
                  x={pad.l}
                  y={y}
                  width={Math.max(scale(it.value), 1)}
                  height={22}
                  rx={4}
                  fill={CHART_COLORS[i % CHART_COLORS.length]}
                >
                  <title>{`${it.label}: ${fmt(it.value)}`}</title>
                </rect>
                <text
                  x={pad.l + scale(it.value) + 6}
                  y={y + 15}
                  fontSize={11}
                  fill="var(--text)"
                >
                  {fmt(it.value)}
                </text>
              </g>
            );
          })}
        </>
      ) : (
        <>
          {items.map((it, i) => {
            const bw = (W - pad.l - pad.r) / items.length;
            const x = pad.l + i * bw;
            const h = scale(it.value);
            return (
              <g key={it.label}>
                <rect
                  x={x + 4}
                  y={H - pad.b - h}
                  width={bw - 8}
                  height={Math.max(h, 1)}
                  rx={4}
                  fill={CHART_COLORS[i % CHART_COLORS.length]}
                >
                  <title>{`${it.label}: ${fmt(it.value)}`}</title>
                </rect>
                <text
                  x={x + bw / 2}
                  y={H - pad.b + 14}
                  fontSize={11}
                  fill="var(--muted)"
                  textAnchor="middle"
                >
                  {it.label}
                </text>
              </g>
            );
          })}
        </>
      )}
    </ChartFrame>
  );
}
