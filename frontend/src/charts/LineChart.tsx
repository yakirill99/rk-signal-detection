/* LineChart: серии + полоса ДИ + вертикальная отметка точки отказа (FR-3.1, FR-3.3). */

import { CHART_COLORS, ChartFrame, niceTicks, type Series } from "./base";

export type LineChartProps = {
  series: Series[];
  xLabel: string;
  yLabel: string;
  /** вертикальная линия: значение X + подпись */
  marker?: { x: number; label: string };
  /** формат значения по X (для подписей) */
  fmtX?: (v: number) => string;
  height?: number;
  title?: string;
};

export default function LineChart({
  series,
  xLabel,
  yLabel,
  marker,
  fmtX = (v) => String(v),
  height = 360,
  title = "Линейный график",
}: LineChartProps) {
  const W = 640;
  const H = height;
  const pad = { l: 52, r: 16, t: 16, b: 40 };
  const allYs = series.flatMap((s) => [
    ...s.ys,
    ...(s.band ? [...s.band.lo, ...s.band.hi] : []),
  ]);
  const allXs = series.flatMap((s) => s.xs);
  const yMin = Math.min(...allYs, 0);
  const yMax = Math.max(...allYs, 1);
  const xMin = Math.min(...allXs, 0);
  const xMax = Math.max(...allXs, 1) || 1;
  const sx = (v: number) =>
    pad.l + ((v - xMin) / (xMax - xMin)) * (W - pad.l - pad.r);
  const sy = (v: number) =>
    H - pad.b - ((v - yMin) / (yMax - yMin)) * (H - pad.t - pad.b);
  const yTicks = niceTicks(yMin, yMax, 5);

  return (
    <ChartFrame width={W} height={H} title={title}>
      {/* сетка и ось Y */}
      {yTicks.map((t) => (
        <g key={`y${t}`}>
          <line
            x1={pad.l}
            x2={W - pad.r}
            y1={sy(t)}
            y2={sy(t)}
            stroke="var(--border)"
            strokeWidth={1}
          />
          <text
            x={pad.l - 8}
            y={sy(t) + 4}
            fontSize={11}
            fill="var(--muted)"
            textAnchor="end"
          >
            {t.toFixed(2)}
          </text>
        </g>
      ))}
      {/* ось X */}
      <line
        x1={pad.l}
        x2={W - pad.r}
        y1={H - pad.b}
        y2={H - pad.b}
        stroke="var(--border)"
      />
      {(allXs.length ? allXs : [0]).map((v, i) => (
        <text
          key={`x${i}`}
          x={sx(v)}
          y={H - pad.b + 16}
          fontSize={11}
          fill="var(--muted)"
          textAnchor="middle"
        >
          {fmtX(v)}
        </text>
      ))}
      <text
        x={W / 2}
        y={H - 6}
        fontSize={12}
        fill="var(--muted)"
        textAnchor="middle"
      >
        {xLabel}
      </text>
      <text
        x={12}
        y={H / 2}
        fontSize={12}
        fill="var(--muted)"
        textAnchor="middle"
        transform={`rotate(-90 12 ${H / 2})`}
      >
        {yLabel}
      </text>
      {/* полосы ДИ */}
      {series.map((s, si) =>
        s.band ? (
          <path
            key={`band${s.name}`}
            d={`${s.xs.map((x, i) => `${i === 0 ? "M" : "L"}${sx(x)},${sy(s.band!.hi[i])}`).join(" ")} ${[
              ...s.xs,
            ]
              .map((x, i) => `L${sx(x)},${sy(s.band!.lo[s.xs.length - 1 - i])}`)
              .join(" ")} Z`}
            fill={CHART_COLORS[si % CHART_COLORS.length]}
            opacity={0.12}
          >
            <title>{`95% ДИ: ${s.name}`}</title>
          </path>
        ) : null,
      )}
      {/* линии серий */}
      {series.map((s, si) => (
        <g key={s.name}>
          <polyline
            fill="none"
            stroke={CHART_COLORS[si % CHART_COLORS.length]}
            strokeWidth={2}
            points={s.xs.map((x, i) => `${sx(x)},${sy(s.ys[i])}`).join(" ")}
          >
            <title>{`${s.name}: ${s.ys.map((v) => v.toFixed(3)).join(", ")}`}</title>
          </polyline>
          {s.xs.map((x, i) => (
            <circle
              key={`p${i}`}
              cx={sx(x)}
              cy={sy(s.ys[i])}
              r={2.5}
              fill={CHART_COLORS[si % CHART_COLORS.length]}
            >
              <title>{`${s.name} @ ${fmtX(x)}: ${s.ys[i].toFixed(3)}`}</title>
            </circle>
          ))}
        </g>
      ))}
      {/* отметка точки отказа */}
      {marker && marker.x >= xMin && marker.x <= xMax ? (
        <g>
          <line
            x1={sx(marker.x)}
            x2={sx(marker.x)}
            y1={pad.t}
            y2={H - pad.b}
            stroke="var(--bad)"
            strokeDasharray="6 4"
            strokeWidth={1.5}
          />
          <text
            x={sx(marker.x) + 4}
            y={pad.t + 12}
            fontSize={11}
            fill="var(--bad)"
          >
            {marker.label}
          </text>
        </g>
      ) : null}
      {/* легенда */}
      {series.map((s, si) => (
        <g key={`leg${s.name}`} transform={`translate(${pad.l + si * 110}, 0)`}>
          <line
            x1={0}
            x2={16}
            y1={10}
            y2={10}
            stroke={CHART_COLORS[si % CHART_COLORS.length]}
            strokeWidth={2}
          />
          <text x={20} y={14} fontSize={11} fill="var(--muted)">
            {s.name}
          </text>
        </g>
      ))}
    </ChartFrame>
  );
}
