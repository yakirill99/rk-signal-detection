/* RiskCurve: coverage (X) vs risk (Y) по линиям на уровень деградации (FR-5.1). */

import { CHART_COLORS, ChartFrame, niceTicks } from "./base";

export type RiskCurveProps = {
  curves: Array<{
    name: string;
    coverage: number[];
    risk: number[];
    current?: { coverage: number; risk: number };
  }>;
  /** выделенная точка (слайдер τ) */
  highlight?: { coverage: number; risk: number; tau: number };
  maxRisk?: number;
  title?: string;
};

export default function RiskCurve({
  curves,
  highlight,
  maxRisk = 0.05,
  title = "Кривая coverage-risk",
}: RiskCurveProps) {
  const W = 640;
  const H = 380;
  const pad = { l: 52, r: 16, t: 18, b: 42 };
  const xMax = 1;
  const yMax = Math.max(
    0.3,
    ...curves.flatMap((c) => c.risk),
    highlight?.risk ?? 0,
  );
  const sx = (v: number) => pad.l + v * (W - pad.l - pad.r);
  const sy = (v: number) => H - pad.b - (v / yMax) * (H - pad.t - pad.b);
  const xTicks = niceTicks(0, xMax, 5);
  const yTicks = niceTicks(0, yMax, 5);

  return (
    <ChartFrame width={W} height={H} title={title}>
      {yTicks.map((t) => (
        <g key={`y${t}`}>
          <line
            x1={pad.l}
            x2={W - pad.r}
            y1={sy(t)}
            y2={sy(t)}
            stroke="var(--border)"
          />
          <text
            x={pad.l - 8}
            y={sy(t) + 4}
            fontSize={11}
            fill="var(--muted)"
            textAnchor="end"
          >
            {(t * 100).toFixed(0)}%
          </text>
        </g>
      ))}
      {xTicks.map((t) => (
        <text
          key={`x${t}`}
          x={sx(t)}
          y={H - pad.b + 16}
          fontSize={11}
          fill="var(--muted)"
          textAnchor="middle"
        >
          {(t * 100).toFixed(0)}%
        </text>
      ))}
      <text
        x={W / 2}
        y={H - 8}
        fontSize={12}
        fill="var(--muted)"
        textAnchor="middle"
      >
        покрытие (coverage)
      </text>
      <text
        x={12}
        y={H / 2}
        fontSize={12}
        fill="var(--muted)"
        textAnchor="middle"
        transform={`rotate(-90 12 ${H / 2})`}
      >
        риск (доля ошибок)
      </text>
      {/* порог допустимого риска */}
      <line
        x1={pad.l}
        x2={W - pad.r}
        y1={sy(maxRisk)}
        y2={sy(maxRisk)}
        stroke="var(--ok)"
        strokeDasharray="4 4"
      />
      <text
        x={W - pad.r - 4}
        y={sy(maxRisk) - 4}
        fontSize={10}
        fill="var(--ok)"
        textAnchor="end"
      >
        риск ≤ 5%
      </text>
      {curves.map((c, si) => (
        <g key={c.name}>
          <polyline
            fill="none"
            stroke={CHART_COLORS[si % CHART_COLORS.length]}
            strokeWidth={2}
            points={c.coverage
              .map((cv, i) => `${sx(cv)},${sy(c.risk[i])}`)
              .join(" ")}
          >
            <title>{c.name}</title>
          </polyline>
          {c.current ? (
            <circle
              cx={sx(c.current.coverage)}
              cy={sy(c.current.risk)}
              r={4}
              fill={CHART_COLORS[si % CHART_COLORS.length]}
            >
              <title>{`${c.name}: coverage ${(c.current.coverage * 100).toFixed(0)}%, risk ${(c.current.risk * 100).toFixed(1)}%`}</title>
            </circle>
          ) : null}
        </g>
      ))}
      {highlight ? (
        <g>
          <circle
            cx={sx(highlight.coverage)}
            cy={sy(highlight.risk)}
            r={6}
            fill="none"
            stroke="var(--accent)"
            strokeWidth={2}
          >
            <title>{`τ=${highlight.tau.toFixed(2)}: coverage ${(highlight.coverage * 100).toFixed(0)}%, risk ${(highlight.risk * 100).toFixed(1)}%`}</title>
          </circle>
        </g>
      ) : null}
      {curves.map((c, si) => (
        <g key={`leg${c.name}`} transform={`translate(${pad.l + si * 130}, 0)`}>
          <line
            x1={0}
            x2={16}
            y1={12}
            y2={12}
            stroke={CHART_COLORS[si % CHART_COLORS.length]}
            strokeWidth={2}
          />
          <text x={20} y={16} fontSize={11} fill="var(--muted)">
            {c.name}
          </text>
        </g>
      ))}
    </ChartFrame>
  );
}
