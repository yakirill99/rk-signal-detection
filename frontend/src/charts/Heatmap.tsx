/* Heatmap: карта важности каналов на схеме головы 10–20 (FR-4.1). */

import { ChartFrame } from "./base";

export type HeatmapProps = {
  /** значение на канал: drop_pp */
  values: Record<string, number>;
  title?: string;
};

/** статические координаты 10–20 (единицы: нос вверх), согласованы с backend core/channels.py */
const POS: Record<string, [number, number]> = {
  Fz: [0.0, 0.55],
  FC3: [-0.35, 0.3],
  FC1: [-0.15, 0.3],
  FCz: [0, 0.3],
  FC2: [0.15, 0.3],
  FC4: [0.35, 0.3],
  C5: [-0.55, 0.0],
  C3: [-0.35, 0.0],
  Cz: [0.0, 0.0],
  C4: [0.35, 0.0],
  C6: [0.55, 0.0],
  CP3: [-0.35, -0.3],
  CP1: [-0.15, -0.3],
  CPz: [0.0, -0.3],
  CP2: [0.15, -0.3],
  CP4: [0.35, -0.3],
  P1: [-0.15, -0.55],
  Pz: [0.0, -0.55],
  P2: [0.15, -0.55],
  PO7: [-0.5, -0.75],
  PO3: [-0.2, -0.75],
  POz: [0.0, -0.75],
  Fp1: [-0.3, 0.9],
  Fp2: [0.3, 0.9],
  T7: [-0.8, 0.15],
  T8: [0.8, 0.15],
  P7: [-0.6, -0.55],
  P8: [0.6, -0.55],
  O1: [-0.25, -0.9],
  O2: [0.25, -0.9],
};

const EXTRA_POS: Record<string, [number, number]> = {
  // 64-канальный EEGMMIDB: не попавшие в основную таблицу размещаем по дугам
  AFz: [0, 0.75],
  AF7: [-0.5, 0.7],
  AF8: [0.5, 0.7],
  FC5: [-0.45, 0.3],
  FC6: [0.45, 0.3],
  FT9: [-0.75, 0.15],
  FT10: [0.75, 0.15],
  C1: [-0.1, 0.0],
  C2: [0.1, 0.0],
  CP5: [-0.45, -0.3],
  CP6: [0.45, -0.3],
  P5: [-0.5, -0.55],
  P6: [0.5, -0.55],
  PO4: [0.2, -0.75],
  PO8: [0.5, -0.75],
  Iz: [0.0, -1.0],
  F1: [-0.15, 0.55],
  F2: [0.15, 0.55],
  F3: [-0.35, 0.55],
  F4: [0.35, 0.55],
  F5: [-0.5, 0.55],
  F6: [0.5, 0.55],
  F7: [-0.6, 0.55],
  F8: [0.6, 0.55],
  FT7: [-0.7, 0.15],
  FT8: [0.7, 0.15],
  TP7: [-0.75, -0.15],
  TP8: [0.75, -0.15],
  CPz: [0, -0.3],
  PO9: [-0.35, -0.75],
  PO10: [0.35, -0.75],
  P9: [-0.7, -0.7],
  P10: [0.7, -0.7],
  I1: [-0.12, -1.0],
  I2: [0.12, -1.0],
  TP9: [-0.85, -0.3],
  TP10: [0.85, -0.3],
};

export function colorFor(v: number, maxAbs: number): string {
  const t = maxAbs > 0 ? Math.min(Math.abs(v) / maxAbs, 1) : 0;
  // от нейтрального к красному
  const alpha = 0.15 + 0.85 * t;
  return v >= 0 ? `rgba(220,38,38,${alpha})` : `rgba(37,99,235,${alpha})`;
}

export default function Heatmap({
  values,
  title = "Теплокарта каналов",
}: HeatmapProps) {
  const W = 560;
  const H = 560;
  const cx = W / 2;
  const cy = H / 2 + 10;
  const R = 200;
  const entries = Object.entries(values);
  const maxAbs = Math.max(...entries.map(([, v]) => Math.abs(v)), 0.001);

  const posOf = (name: string): [number, number] => {
    const key = name
      .toUpperCase()
      .replace("EEG ", "")
      .replace("-REF", "")
      .trim();
    if (key in POS) return POS[key];
    if (key in EXTRA_POS) return EXTRA_POS[key];
    // неизвестный канал — по кругу
    const idx = Object.keys(values).indexOf(name);
    const ang = (2 * Math.PI * idx) / Math.max(Object.keys(values).length, 1);
    return [1.2 * Math.cos(ang), 1.2 * Math.sin(ang)];
  };

  return (
    <ChartFrame width={W} height={H} title={title}>
      {/* схематичная голова */}
      <ellipse
        cx={cx}
        cy={cy}
        rx={R}
        ry={R * 1.08}
        fill="none"
        stroke="var(--border)"
        strokeWidth={2}
      />
      <polygon
        points={`${cx - 30},${cy - R * 1.28} ${cx},${cy - R * 1.05} ${cx + 30},${cy - R * 1.28}`}
        fill="none"
        stroke="var(--border)"
        strokeWidth={2}
      />
      {entries.map(([name, v]) => {
        const [px, py] = posOf(name);
        const x = cx + px * R;
        const y = cy - py * R * 1.05;
        return (
          <g key={name}>
            <circle
              cx={x}
              cy={y}
              r={16}
              fill={colorFor(v, maxAbs)}
              stroke="var(--border)"
            >
              <title>{`${name}: ${v >= 0 ? "+" : ""}${v.toFixed(2)} п.п.`}</title>
            </circle>
            <text
              x={x}
              y={y + 4}
              fontSize={10}
              textAnchor="middle"
              fill="var(--text)"
            >
              {name}
            </text>
          </g>
        );
      })}
      {/* шкала */}
      <g>
        <text x={16} y={H - 18} fontSize={11} fill="var(--muted)">
          важность (падение accuracy, п.п.): 0
        </text>
        <rect
          x={250}
          y={H - 26}
          width={40}
          height={12}
          fill={colorFor(maxAbs * 0.5, maxAbs)}
        />
        <rect
          x={292}
          y={H - 26}
          width={40}
          height={12}
          fill={colorFor(maxAbs, maxAbs)}
        />
        <text x={338} y={H - 18} fontSize={11} fill="var(--muted)">
          {maxAbs.toFixed(1)}
        </text>
      </g>
    </ChartFrame>
  );
}
