// Inline-SVG chart primitives for the portfolio summary strip. Dependency-free
// and theme-aware: strokes reference CSS custom properties where the color
// carries meaning, and a fixed categorical ramp where it only separates series.

import { formatCompactMoney } from "./format";

const SECTOR_COLORS = [
  "#6366f1",
  "#0ea5e9",
  "#14b8a6",
  "#f59e0b",
  "#ec4899",
  "#84cc16",
  "#a855f7",
  "#f97316",
  "#22d3ee",
  "#94a3b8",
];

export function ValueSparkline({
  points,
}: {
  points: { date: string; value: number }[];
}) {
  if (points.length < 2) {
    return (
      <div className="flex h-16 items-center">
        <p className="text-xs leading-5 text-subtle">
          Value history appears after a few evaluations.
        </p>
      </div>
    );
  }

  const width = 220;
  const height = 60;
  const values = points.map((p) => p.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const step = width / (points.length - 1);

  const coords = points.map((p, i) => ({
    x: i * step,
    y: height - ((p.value - min) / range) * (height - 12) - 6,
  }));
  const line = coords
    .map((c, i) => `${i === 0 ? "M" : "L"}${c.x.toFixed(1)},${c.y.toFixed(1)}`)
    .join(" ");
  const area = `${line} L${width},${height} L0,${height} Z`;

  const up = values[values.length - 1] >= values[0];
  const stroke = up ? "var(--bull)" : "var(--bear)";
  const gradientId = up ? "spark-up" : "spark-down";
  const last = coords[coords.length - 1];

  return (
    <div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="h-16 w-full"
        preserveAspectRatio="none"
        role="img"
        aria-label={`Portfolio value over the last ${points.length} evaluations, ${
          up ? "up" : "down"
        } overall`}
      >
        <defs>
          <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={stroke} stopOpacity="0.26" />
            <stop offset="100%" stopColor={stroke} stopOpacity="0" />
          </linearGradient>
        </defs>
        <path d={area} fill={`url(#${gradientId})`} />
        <path
          d={line}
          fill="none"
          stroke={stroke}
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          vectorEffect="non-scaling-stroke"
        />
        <circle cx={last.x} cy={last.y} r="2.5" fill={stroke} />
      </svg>
      <div className="mt-1 flex justify-between font-mono text-[10px] text-subtle tnum">
        <span>{formatCompactMoney(min)}</span>
        <span>{formatCompactMoney(max)}</span>
      </div>
    </div>
  );
}

export function SectorDonut({
  exposure,
  unknownPct,
}: {
  exposure: Record<string, number>;
  unknownPct: number;
}) {
  const entries = Object.entries(exposure)
    .filter(([, pct]) => pct > 0)
    .sort((a, b) => b[1] - a[1]);

  if (entries.length === 0) {
    return (
      <div className="flex h-16 items-center">
        <p className="text-xs text-subtle">No sector data yet.</p>
      </div>
    );
  }

  const size = 64;
  const radius = 26;
  const cx = size / 2;
  const cy = size / 2;
  const circumference = 2 * Math.PI * radius;
  const total = entries.reduce((sum, [, pct]) => sum + pct, 0) || 100;
  const top = entries[0];

  // Precompute each arc's start offset so the map stays side-effect free.
  const arcs = entries.reduce<
    { sector: string; dash: number; offset: number }[]
  >((acc, [sector, pct]) => {
    const previous = acc[acc.length - 1];
    const offset = previous ? previous.offset + previous.dash : 0;
    acc.push({ sector, dash: (pct / total) * circumference, offset });
    return acc;
  }, []);

  const segments = arcs.map(({ sector, dash, offset }, i) => (
    <circle
      key={sector}
      cx={cx}
      cy={cy}
      r={radius}
      fill="none"
      stroke={SECTOR_COLORS[i % SECTOR_COLORS.length]}
      strokeWidth="7"
      strokeDasharray={`${Math.max(0, dash - 1.5)} ${circumference - dash + 1.5}`}
      strokeDashoffset={-offset}
      strokeLinecap="round"
      transform={`rotate(-90 ${cx} ${cy})`}
    />
  ));

  return (
    <div className="flex items-center gap-3">
      <div className="relative shrink-0">
        <svg
          viewBox={`0 0 ${size} ${size}`}
          className="size-16"
          role="img"
          aria-label={`Sector exposure, largest is ${top[0]} at ${top[1].toFixed(0)} percent`}
        >
          {segments}
        </svg>
        <span className="pointer-events-none absolute inset-0 grid place-items-center font-mono text-[10px] font-semibold text-foreground">
          {top[1].toFixed(0)}%
        </span>
      </div>
      <ul className="min-w-0 space-y-1 text-[11px] leading-4 text-muted">
        {entries.slice(0, 4).map(([sector, pct], i) => (
          <li key={sector} className="flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className="inline-block size-2 shrink-0 rounded-full"
              style={{ backgroundColor: SECTOR_COLORS[i % SECTOR_COLORS.length] }}
            />
            <span className="truncate">{sector}</span>
            <span className="ml-auto shrink-0 font-mono text-subtle tnum">
              {pct.toFixed(0)}%
            </span>
          </li>
        ))}
        {unknownPct > 0 ? (
          <li className="text-subtle">Unknown {unknownPct.toFixed(0)}%</li>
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
    return (
      <div className="flex h-16 items-center">
        <p className="text-xs text-subtle">No position biases yet.</p>
      </div>
    );
  }
  const pct = (n: number) => `${((n / total) * 100).toFixed(1)}%`;

  const legend = [
    { label: "bullish", count: bullish, dot: "bg-bull" },
    { label: "neutral", count: neutral, dot: "bg-subtle" },
    { label: "bearish", count: bearish, dot: "bg-bear" },
    { label: "watch", count: other, dot: "bg-warn" },
  ].filter((row) => row.count > 0);

  return (
    <div>
      <div
        className="flex h-2.5 w-full gap-0.5 overflow-hidden rounded-full bg-surface-3"
        role="img"
        aria-label={`5 day bias split: ${bullish} bullish, ${neutral} neutral, ${bearish} bearish${
          other > 0 ? `, ${other} watch` : ""
        }`}
      >
        {bullish > 0 ? (
          <div className="rounded-full bg-bull" style={{ width: pct(bullish) }} />
        ) : null}
        {neutral > 0 ? (
          <div className="rounded-full bg-subtle" style={{ width: pct(neutral) }} />
        ) : null}
        {bearish > 0 ? (
          <div className="rounded-full bg-bear" style={{ width: pct(bearish) }} />
        ) : null}
        {other > 0 ? (
          <div className="rounded-full bg-warn" style={{ width: pct(other) }} />
        ) : null}
      </div>
      <ul className="mt-2.5 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-muted">
        {legend.map((row) => (
          <li key={row.label} className="flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className={`inline-block size-2 rounded-full ${row.dot}`}
            />
            <span className="font-mono tnum">{row.count}</span>
            <span className="text-subtle">{row.label}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
