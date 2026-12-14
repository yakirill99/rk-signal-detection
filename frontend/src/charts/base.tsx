/* SVG-примитивы графиков (ADR-0003): viewBox + <title>, никаких canvas и библиотек. */

import type { ReactNode } from "react";

export const CHART_COLORS = [
  "var(--chart-1)",
  "var(--chart-2)",
  "var(--chart-3)",
  "var(--chart-4)",
  "var(--chart-5)",
  "var(--chart-6)",
  "var(--chart-7)",
];

export type Series = {
  /** имя серии (декодер) */
  name: string;
  /** значения по X (уровень деградации) */
  xs: number[];
  /** значения по Y (метрика) */
  ys: number[];
  /** полоса ДИ: нижняя и верхняя границы той же длины */
  band?: { lo: number[]; hi: number[] };
};

export function niceTicks(min: number, max: number, n = 5): number[] {
  if (min === max) return [min];
  const span = max - min;
  const step = Math.pow(10, Math.floor(Math.log10(span / n)));
  const err = span / n / step;
  const mult = err >= 7.5 ? 10 : err >= 3 ? 5 : err >= 1.5 ? 2 : 1;
  const s = step * mult;
  const start = Math.ceil(min / s) * s;
  const out: number[] = [];
  for (let v = start; v <= max + 1e-9; v += s) out.push(+v.toFixed(10));
  return out;
}

type FrameProps = {
  width?: number;
  height?: number;
  title: string;
  children: ReactNode;
  pad?: { l: number; r: number; t: number; b: number };
};

export function ChartFrame({
  width = 640,
  height = 360,
  title,
  children,
}: FrameProps) {
  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      width="100%"
      role="img"
      aria-label={title}
      style={{ maxWidth: width, display: "block" }}
    >
      <title>{title}</title>
      {children}
    </svg>
  );
}
