/* SignalTrace: осциллограмма триала до/после деградации, общая ось времени (FR-2.2). */

import { ChartFrame } from "./base";

export type SignalTraceProps = {
  /** сигнал (n_times,) — общий вид; показываем выбранный канал */
  before: number[];
  after: number[];
  /** время в секундах */
  t?: number[];
  channel: string;
  title?: string;
};

export default function SignalTrace({
  before,
  after,
  t,
  channel,
  title = "Сигнал до/после",
}: SignalTraceProps) {
  const W = 640;
  const H = 240;
  const pad = { l: 46, r: 12, t: 14, b: 30 };
  const times = t ?? before.map((_, i) => i / 250);
  const all = [...before, ...after];
  const yMin = Math.min(...all);
  const yMax = Math.max(...all);
  const span = yMax - yMin || 1;
  const sx = (v: number) =>
    pad.l + (v / (times[times.length - 1] || 1)) * (W - pad.l - pad.r);
  const sy = (v: number) =>
    pad.t + (1 - (v - yMin) / span) * (H - pad.t - pad.b);
  const step = Math.max(1, Math.floor(before.length / 250)); // прореживание для DOM

  const path = (data: number[]) =>
    data
      .filter((_, i) => i % step === 0)
      .map((v, i) => `${i === 0 ? "M" : "L"}${sx(times[i * step])},${sy(v)}`)
      .join(" ");

  return (
    <ChartFrame width={W} height={H} title={title}>
      <text
        x={W / 2}
        y={pad.t + 2}
        fontSize={11}
        fill="var(--muted)"
        textAnchor="middle"
      >
        канал {channel}
      </text>
      <path
        d={path(before)}
        fill="none"
        stroke="var(--chart-1)"
        strokeWidth={1.5}
      >
        <title>до деградации</title>
      </path>
      <path
        d={path(after)}
        fill="none"
        stroke="var(--chart-2)"
        strokeWidth={1.2}
        opacity={0.85}
      >
        <title>после деградации</title>
      </path>
      <line
        x1={pad.l}
        x2={W - pad.r}
        y1={H - pad.b}
        y2={H - pad.b}
        stroke="var(--border)"
      />
      <text
        x={W / 2}
        y={H - 8}
        fontSize={11}
        fill="var(--muted)"
        textAnchor="middle"
      >
        время от cue, с
      </text>
      <g>
        <line
          x1={pad.l + 10}
          x2={pad.l + 34}
          y1={H - 24}
          y2={H - 24}
          stroke="var(--chart-1)"
          strokeWidth={2}
        />
        <text x={pad.l + 40} y={H - 20} fontSize={11} fill="var(--muted)">
          до
        </text>
        <line
          x1={pad.l + 70}
          x2={pad.l + 94}
          y1={H - 24}
          y2={H - 24}
          stroke="var(--chart-2)"
          strokeWidth={2}
        />
        <text x={pad.l + 100} y={H - 20} fontSize={11} fill="var(--muted)">
          после
        </text>
      </g>
    </ChartFrame>
  );
}
