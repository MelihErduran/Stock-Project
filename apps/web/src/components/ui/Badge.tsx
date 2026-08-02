import type { ReactNode } from "react";

import { cn } from "./cn";

export type BadgeTone =
  | "neutral"
  | "brand"
  | "bull"
  | "bear"
  | "warn"
  | "info"
  | "solid-bull"
  | "solid-bear";

const TONES: Record<BadgeTone, string> = {
  neutral: "border-line bg-surface-2 text-muted",
  brand: "border-brand/25 bg-brand-soft text-brand",
  bull: "border-bull-line bg-bull-soft text-bull",
  bear: "border-bear-line bg-bear-soft text-bear",
  warn: "border-warn-line bg-warn-soft text-warn",
  info: "border-info-line bg-info-soft text-info",
  "solid-bull": "border-transparent bg-bull text-white",
  "solid-bear": "border-transparent bg-bear text-white",
};

export function Badge({
  tone = "neutral",
  className,
  children,
  title,
}: {
  tone?: BadgeTone;
  className?: string;
  children: ReactNode;
  title?: string;
}) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium leading-5",
        TONES[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

/** A small colored dot, for legends and status rows. */
export function Dot({
  className,
  style,
}: {
  className?: string;
  style?: React.CSSProperties;
}) {
  return (
    <span
      aria-hidden="true"
      className={cn("inline-block size-2 shrink-0 rounded-full", className)}
      style={style}
    />
  );
}
