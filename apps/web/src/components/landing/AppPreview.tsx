import { cn } from "@/components/ui";

/**
 * Static, non-interactive mock of the product surface used in the landing hero.
 * Pure markup + CSS so it costs nothing at runtime and needs no live data.
 */

const SPARK_POINTS = [
  8, 14, 11, 19, 17, 24, 21, 29, 26, 34, 31, 38, 36, 44, 41, 49, 52, 48, 57, 61,
];

function Sparkline() {
  const width = 240;
  const height = 56;
  const max = Math.max(...SPARK_POINTS);
  const min = Math.min(...SPARK_POINTS);
  const range = max - min || 1;
  const step = width / (SPARK_POINTS.length - 1);
  const coords = SPARK_POINTS.map((value, i) => {
    const x = i * step;
    const y = height - ((value - min) / range) * (height - 10) - 5;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="h-14 w-full"
      aria-hidden="true"
      preserveAspectRatio="none"
    >
      <defs>
        <linearGradient id="spark-fill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--bull)" stopOpacity="0.28" />
          <stop offset="100%" stopColor="var(--bull)" stopOpacity="0" />
        </linearGradient>
      </defs>
      <path
        d={`M${coords.join(" L")} L${width},${height} L0,${height} Z`}
        fill="url(#spark-fill)"
      />
      <path
        d={`M${coords.join(" L")}`}
        fill="none"
        stroke="var(--bull)"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function MiniBias({
  horizon,
  label,
  tone,
  width,
}: {
  horizon: string;
  label: string;
  tone: "bull" | "bear" | "flat";
  width: string;
}) {
  const toneClass =
    tone === "bull"
      ? "bg-bull-soft text-bull"
      : tone === "bear"
        ? "bg-bear-soft text-bear"
        : "bg-surface-3 text-muted";
  const barClass =
    tone === "bull" ? "bg-bull" : tone === "bear" ? "bg-bear" : "bg-subtle";
  return (
    <div className="min-w-0 flex-1">
      <p className="text-[9px] font-semibold uppercase tracking-[0.14em] text-subtle">
        {horizon}
      </p>
      <span
        className={cn(
          "mt-1 inline-block max-w-full truncate rounded-md px-1.5 py-0.5 text-[10px] font-medium",
          toneClass,
        )}
      >
        {label}
      </span>
      <div className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-surface-3">
        <div className={cn("h-full rounded-full", barClass)} style={{ width }} />
      </div>
    </div>
  );
}

const MOCK_POSITIONS = [
  {
    symbol: "NVDA",
    price: "$174.20",
    day: "+2.14%",
    up: true,
    weight: "18.4% of book",
    note: "Bias firmed on supply-chain commentary; earnings in 6 sessions.",
    attention: 7,
    biases: [
      { horizon: "1D", label: "lean bullish", tone: "bull" as const, width: "62%" },
      { horizon: "5D", label: "bullish", tone: "bull" as const, width: "78%" },
      { horizon: "20D", label: "neutral", tone: "flat" as const, width: "44%" },
    ],
  },
  {
    symbol: "AAPL",
    price: "$232.86",
    day: "-0.42%",
    up: false,
    weight: "12.1% of book",
    note: "Services momentum intact, hardware cycle read is cooling.",
    attention: 3,
    biases: [
      { horizon: "1D", label: "neutral", tone: "flat" as const, width: "40%" },
      { horizon: "5D", label: "lean bearish", tone: "bear" as const, width: "55%" },
      { horizon: "20D", label: "lean bullish", tone: "bull" as const, width: "58%" },
    ],
  },
];

export function AppPreview({ className }: { className?: string }) {
  return (
    <div className={cn("relative", className)} aria-hidden="true">
      {/* Ambient glow behind the mock */}
      <div className="pointer-events-none absolute -inset-12 -z-10 animate-drift rounded-full bg-[radial-gradient(circle_at_60%_35%,color-mix(in_srgb,var(--brand)_28%,transparent),transparent_62%)] blur-2xl" />

      <div className="animate-scale-in overflow-hidden rounded-2xl border border-line bg-surface shadow-pop">
        {/* Window chrome */}
        <div className="flex items-center gap-2 border-b border-line bg-surface-2 px-4 py-2.5">
          <span className="size-2.5 rounded-full bg-bear/60" />
          <span className="size-2.5 rounded-full bg-warn/60" />
          <span className="size-2.5 rounded-full bg-bull/60" />
          <p className="ml-2 truncate font-mono text-[10px] text-subtle">
            signalos.app/dashboard
          </p>
        </div>

        <div className="space-y-3 bg-background p-4">
          {/* Summary strip */}
          <div className="animate-fade-up rounded-xl border border-line bg-surface p-4">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-subtle">
                  Total value
                </p>
                <p className="mt-1 font-mono text-2xl font-semibold tracking-tight text-foreground tnum">
                  $248,712
                </p>
                <p className="mt-0.5 text-xs text-bull tnum">
                  +$1,842 (+0.74%) today
                </p>
              </div>
              <span className="rounded-full border border-bull-line bg-bull-soft px-2.5 py-0.5 text-[11px] font-medium text-bull">
                steady
              </span>
            </div>
            <div className="mt-3">
              <Sparkline />
            </div>
            <div className="mt-3 flex h-1.5 overflow-hidden rounded-full bg-surface-3">
              <div className="bg-bull" style={{ width: "58%" }} />
              <div className="bg-subtle" style={{ width: "24%" }} />
              <div className="bg-bear" style={{ width: "18%" }} />
            </div>
            <p className="mt-2 text-[10px] text-subtle">
              5d bias · 7 bullish · 3 neutral · 2 bearish
            </p>
          </div>

          {/* Position cards */}
          {MOCK_POSITIONS.map((position, i) => (
            <div
              key={position.symbol}
              className="animate-fade-up rounded-xl border border-line bg-surface p-4"
              style={{ animationDelay: `${180 + i * 140}ms` }}
            >
              <div className="flex items-baseline justify-between gap-2">
                <div className="flex items-center gap-2">
                  <p className="font-mono text-sm font-semibold text-foreground">
                    {position.symbol}
                  </p>
                  {position.attention >= 5 ? (
                    <span className="rounded-full bg-warn-soft px-1.5 py-0.5 text-[9px] font-bold text-warn">
                      ATTN {position.attention}
                    </span>
                  ) : null}
                </div>
                <p className="font-mono text-xs text-foreground tnum">
                  {position.price}{" "}
                  <span className={position.up ? "text-bull" : "text-bear"}>
                    {position.day}
                  </span>
                </p>
              </div>
              <p className="mt-0.5 text-[10px] text-subtle">{position.weight}</p>
              <div className="mt-3 flex gap-2">
                {position.biases.map((bias) => (
                  <MiniBias key={bias.horizon} {...bias} />
                ))}
              </div>
              <p className="mt-3 text-[11px] leading-5 text-muted">
                {position.note}
              </p>
            </div>
          ))}
        </div>
      </div>

      {/* Floating "agents" chip */}
      <div
        className="absolute -bottom-5 -left-4 hidden animate-fade-up rounded-xl border border-line bg-surface px-3 py-2 shadow-pop sm:block"
        style={{ animationDelay: "520ms" }}
      >
        <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-subtle">
          Pipeline
        </p>
        <p className="mt-1 text-xs font-medium text-foreground">
          6 agents · 3 horizons
        </p>
      </div>
    </div>
  );
}
