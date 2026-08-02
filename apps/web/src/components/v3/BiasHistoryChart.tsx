import { cn } from "@/components/ui";
import type { V3PositionHistoryPoint } from "@/types/v3";

import { biasStyle } from "./format";

const BIAS_RANK: Record<string, number> = {
  strong_bearish: 0,
  bearish: 1,
  lean_bearish: 2,
  high_risk_watch: 3,
  neutral: 4,
  lean_bullish: 5,
  bullish: 6,
  strong_bullish: 7,
};
const BIAS_RANK_MAX = 7;
const NEUTRAL_RANK = 4;

export function BiasHistoryChart({ items }: { items: V3PositionHistoryPoint[] }) {
  if (items.length === 0) {
    return (
      <p className="text-sm leading-6 text-subtle">
        No history yet. Re-run evaluations across a few days to see the 5d bias
        trajectory.
      </p>
    );
  }

  // Wide viewBox so the chart fills the card instead of being letterboxed by
  // `preserveAspectRatio` at desktop widths.
  const width = 1100;
  const height = 150;
  const pad = 20;
  const usableW = width - pad * 2;
  const usableH = height - pad * 2;
  const yFor = (rank: number) => pad + usableH - (rank / BIAS_RANK_MAX) * usableH;

  const points = items.map((item, i) => {
    const rank = BIAS_RANK[item.bias_5d ?? "neutral"] ?? NEUTRAL_RANK;
    const x =
      items.length === 1
        ? pad + usableW / 2
        : pad + (i / (items.length - 1)) * usableW;
    return { x, y: yFor(rank), rank, item };
  });

  const line = points
    .map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`)
    .join(" ");
  const neutralY = yFor(NEUTRAL_RANK);
  const area = `${line} L${points[points.length - 1].x.toFixed(1)},${neutralY} L${points[0].x.toFixed(1)},${neutralY} Z`;

  const last = points[points.length - 1];
  const trendUp = last.rank >= NEUTRAL_RANK;
  const stroke = trendUp ? "var(--bull)" : "var(--bear)";

  return (
    <div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="h-36 w-full"
        role="img"
        aria-label="30-day 5-day bias trajectory"
      >
        <defs>
          <linearGradient id="bias-fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={stroke} stopOpacity="0.2" />
            <stop offset="100%" stopColor={stroke} stopOpacity="0.02" />
          </linearGradient>
        </defs>

        {[0, 2, NEUTRAL_RANK, 6, BIAS_RANK_MAX].map((rank) => (
          <line
            key={rank}
            x1={pad}
            x2={width - pad}
            y1={yFor(rank)}
            y2={yFor(rank)}
            stroke="var(--line)"
            strokeWidth="1"
            strokeDasharray={rank === NEUTRAL_RANK ? "0" : "2 4"}
          />
        ))}

        <text
          x={pad}
          y={yFor(BIAS_RANK_MAX) - 5}
          fill="var(--ink-3)"
          fontSize="9"
          fontFamily="var(--font-geist-mono), monospace"
        >
          bullish
        </text>
        <text
          x={pad}
          y={yFor(0) + 12}
          fill="var(--ink-3)"
          fontSize="9"
          fontFamily="var(--font-geist-mono), monospace"
        >
          bearish
        </text>

        <path d={area} fill="url(#bias-fill)" />
        <path
          d={line}
          fill="none"
          stroke={stroke}
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        {points.map((p) => (
          <circle
            key={p.item.snapshot_id}
            cx={p.x}
            cy={p.y}
            r="3"
            fill="var(--surface)"
            stroke={stroke}
            strokeWidth="1.8"
          />
        ))}
      </svg>

      <div className="mt-3 flex flex-wrap gap-1.5 border-t border-line pt-3">
        {items.slice(-8).map((item) => (
          <span
            key={item.snapshot_id}
            className={cn(
              "rounded-md px-1.5 py-0.5 font-mono text-[10px] font-medium capitalize",
              biasStyle(item.bias_5d),
            )}
            title={item.snapshot_date}
          >
            {item.snapshot_date.slice(5)} ·{" "}
            {(item.bias_5d ?? "—").replace(/_/g, " ")}
          </span>
        ))}
      </div>
    </div>
  );
}
