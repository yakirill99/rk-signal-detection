/* ConfusionMatrix: матрица ошибок (FR-2.4, модалка в лаборатории). */

import { CHART_COLORS, ChartFrame } from "./base";

export type ConfusionMatrixProps = {
  /** matrix[true][pred] */
  matrix: number[][];
  labels?: string[];
  title?: string;
  /** нормировать по строкам (доли) */
  normalize?: boolean;
};

export default function ConfusionMatrix({
  matrix,
  labels,
  title = "Матрица ошибок",
  normalize = true,
}: ConfusionMatrixProps) {
  const n = matrix.length;
  const W = 360;
  const H = 360;
  const pad = 70;
  const cell = (W - pad * 1.4) / n;
  const rowSums = matrix.map((row) => row.reduce((a, b) => a + b, 0) || 1);
  const maxV = Math.max(...matrix.flat(), 1);
  const names = labels ?? matrix.map((_, i) => String(i));

  return (
    <ChartFrame width={W} height={H} title={title}>
      {matrix.map((row, i) =>
        row.map((v, j) => {
          const val = normalize ? v / rowSums[i] : v;
          const alpha = 0.08 + 0.85 * (val / (normalize ? 1 : maxV));
          return (
            <g key={`${i}-${j}`}>
              <rect
                x={pad + j * cell}
                y={pad + i * cell}
                width={cell - 2}
                height={cell - 2}
                rx={4}
                fill={CHART_COLORS[2]}
                opacity={alpha}
              >
                <title>{`истина ${names[i]}, предсказано ${names[j]}: ${(val * 100).toFixed(1)}%`}</title>
              </rect>
              <text
                x={pad + j * cell + cell / 2 - 1}
                y={pad + i * cell + cell / 2 + 4}
                fontSize={12}
                textAnchor="middle"
                fill="var(--text)"
              >
                {(val * 100).toFixed(0)}
              </text>
            </g>
          );
        }),
      )}
      {names.map((nm, i) => (
        <text
          key={`c${i}`}
          x={pad + i * cell + cell / 2 - 1}
          y={pad - 10}
          fontSize={11}
          fill="var(--muted)"
          textAnchor="middle"
        >
          {nm}
        </text>
      ))}
      {names.map((nm, i) => (
        <text
          key={`r${i}`}
          x={pad - 12}
          y={pad + i * cell + cell / 2 + 4}
          fontSize={11}
          fill="var(--muted)"
          textAnchor="end"
        >
          {nm}
        </text>
      ))}
      <text
        x={pad + (cell * n) / 2}
        y={pad + cell * n + 24}
        fontSize={12}
        fill="var(--muted)"
        textAnchor="middle"
      >
        предсказано →
      </text>
      <text
        x={26}
        y={pad + (cell * n) / 2}
        fontSize={12}
        fill="var(--muted)"
        textAnchor="middle"
        transform={`rotate(-90 26 ${pad + (cell * n) / 2})`}
      >
        истина →
      </text>
    </ChartFrame>
  );
}
