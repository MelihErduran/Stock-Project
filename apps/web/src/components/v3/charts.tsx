// Minimal inline-SVG chart primitives for the portfolio summary strip.

const SECTOR_COLORS = [
  "#0d9488",
  "#6366f1",
  "#f59e0b",
  "#ef4444",
  "#3b82f6",
  "#a855f7",
  "#84cc16",
  "#f97316",
  "#14b8a6",
  "#64748b",
];

export function ValueSparkline({
  points,
}: {
  points: { date: string; value: number }[];
}) {
  if (points.length < 2) {
    return (
      <p className="text-xs text-zinc-400">
        Value history appears after a few evaluations.
      </p>
    );
  }
  const width = 200;
  const height = 56;
  const values = points.map((p) => p.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const step = width / (points.length - 1);
  const path = points
    .map((p, i) => {
      const x = i * step;
      const y = height - ((p.value - min) / range) * (height - 8) - 4;
      return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  const up = values[values.length - 1] >= values[0];

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="h-14 w-full"
      role="img"
      aria-label="Portfolio value over the last 30 days"
    >
      <path
        d={path}
        fill="none"
        stroke={up ? "#059669" : "#ef4444"}
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function SectorDonut({
  exposure,
  unknownPct,
}: {
  exposure: Record<string, number>;
  unknownPct: number;
}) {
  const entries = Object.entries(exposure).filter(([, pct]) => pct > 0);
  if (entries.length === 0) {
    return <p className="text-xs text-zinc-400">No sector data yet.</p>;
  }
  const size = 56;
  const radius = 22;
  const cx = size / 2;
  const cy = size / 2;
  const circumference = 2 * Math.PI * radius;
  const total = entries.reduce((sum, [, pct]) => sum + pct, 0) || 100;

  let offset = 0;
  const segments = entries.map(([sector, pct], i) => {
    const fraction = pct / total;
    const dash = fraction * circumference;
    const segment = (
      <circle
        key={sector}
        cx={cx}
        cy={cy}
        r={radius}
        fill="none"
        stroke={SECTOR_COLORS[i % SECTOR_COLORS.length]}
        strokeWidth="8"
        strokeDasharray={`${dash} ${circumference - dash}`}
        strokeDashoffset={-offset}
        transform={`rotate(-90 ${cx} ${cy})`}
      />
    );
    offset += dash;
    return segment;
  });

  return (
    <div className="flex items-center gap-3">
      <svg
        viewBox={`0 0 ${size} ${size}`}
        className="h-14 w-14 shrink-0"
        role="img"
        aria-label="Sector exposure"
      >
        {segments}
      </svg>
      <ul className="space-y-0.5 text-[11px] leading-4 text-zinc-500">
        {entries.slice(0, 4).map(([sector, pct], i) => (
          <li key={sector} className="flex items-center gap-1.5">
            <span
              className="inline-block h-2 w-2 rounded-full"
              style={{ backgroundColor: SECTOR_COLORS[i % SECTOR_COLORS.length] }}
            />
            {sector} {pct.toFixed(0)}%
          </li>
        ))}
        {unknownPct > 0 ? (
          <li className="text-zinc-400">Unknown {unknownPct.toFixed(0)}%</li>
        ) : null}
      </ul>
    </div>
  );
}

export function BiasDistributionBar({
  bullish,
  neutral,
  bearish,
  other,
}: {
  bullish: number;
  neutral: number;
  bearish: number;
  other: number;
}) {
  const total = bullish + neutral + bearish + other;
  if (total === 0) {
    return <p className="text-xs text-zinc-400">No position biases yet.</p>;
  }
  const pct = (n: number) => `${((n / total) * 100).toFixed(1)}%`;

  return (
    <div>
      <div className="flex h-3 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
        {bullish > 0 ? (
          <div className="bg-emerald-500" style={{ width: pct(bullish) }} />
        ) : null}
        {neutral > 0 ? (
          <div className="bg-zinc-400" style={{ width: pct(neutral) }} />
        ) : null}
        {bearish > 0 ? (
          <div className="bg-red-500" style={{ width: pct(bearish) }} />
        ) : null}
        {other > 0 ? (
          <div className="bg-amber-400" style={{ width: pct(other) }} />
        ) : null}
      </div>
      <p className="mt-1.5 text-[11px] text-zinc-500">
        5d bias: {bullish} bullish · {neutral} neutral · {bearish} bearish
        {other > 0 ? ` · ${other} watch` : ""}
      </p>
    </div>
  );
}
