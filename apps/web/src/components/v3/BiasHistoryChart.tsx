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

export function BiasHistoryChart({ items }: { items: V3PositionHistoryPoint[] }) {
  if (items.length === 0) {
    return (
      <p className="text-sm text-zinc-400">
        No history yet. Re-run evaluations across a few days to see the 5d bias
        trajectory.
      </p>
    );
  }

  const width = 560;
  const height = 120;
  const pad = 16;
  const usableW = width - pad * 2;
  const usableH = height - pad * 2;

  const points = items.map((item, i) => {
    const rank = BIAS_RANK[item.bias_5d ?? "neutral"] ?? 4;
    const x =
      items.length === 1
        ? pad + usableW / 2
        : pad + (i / (items.length - 1)) * usableW;
    const y = pad + usableH - (rank / BIAS_RANK_MAX) * usableH;
    return { x, y, item };
  });

  const path = points
    .map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`)
    .join(" ");

  return (
    <div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="h-28 w-full"
        role="img"
        aria-label="30-day 5d bias trajectory"
      >
        {/* Guide lines */}
        {[0, 1, 2, 3, 4, 5].map((rank) => {
          const y = pad + usableH - (rank / 5) * usableH;
          return (
            <line
              key={rank}
              x1={pad}
              x2={width - pad}
              y1={y}
              y2={y}
              stroke="#e4e4e7"
              strokeWidth="1"
              strokeDasharray={rank === 3 ? "0" : "2 3"}
            />
          );
        })}
        <path
          d={path}
          fill="none"
          stroke="#6366f1"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        {points.map((p) => (
          <circle
            key={p.item.snapshot_id}
            cx={p.x}
            cy={p.y}
            r="3.5"
            fill="#6366f1"
          />
        ))}
      </svg>
      <div className="mt-2 flex flex-wrap gap-2">
        {items.slice(-8).map((item) => (
          <span
            key={item.snapshot_id}
            className={`rounded-md px-1.5 py-0.5 text-[10px] font-medium ${biasStyle(item.bias_5d)}`}
            title={item.snapshot_date}
          >
            {item.snapshot_date.slice(5)} · {(item.bias_5d ?? "—").replace(/_/g, " ")}
          </span>
        ))}
      </div>
    </div>
  );
}
