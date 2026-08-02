import type { ReactNode } from "react";

import { cn } from "./cn";

export type AlertTone = "info" | "warn" | "error" | "success";

const ALERT_TONES: Record<AlertTone, string> = {
  info: "border-info-line bg-info-soft text-info",
  warn: "border-warn-line bg-warn-soft text-warn",
  error: "border-bear-line bg-bear-soft text-bear",
  success: "border-bull-line bg-bull-soft text-bull",
};

const ALERT_ICONS: Record<AlertTone, string> = {
  info: "i",
  warn: "!",
  error: "!",
  success: "✓",
};

export function Alert({
  tone = "info",
  title,
  children,
  action,
  className,
}: {
  tone?: AlertTone;
  title?: ReactNode;
  children?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={cn(
        "flex flex-wrap items-start gap-3 rounded-xl border px-4 py-3 text-sm",
        ALERT_TONES[tone],
        className,
      )}
    >
      <span
        aria-hidden="true"
        className="mt-0.5 flex size-4.5 shrink-0 items-center justify-center rounded-full border border-current text-[10px] font-bold"
      >
        {ALERT_ICONS[tone]}
      </span>
      <div className="min-w-0 flex-1">
        {title ? <p className="font-medium">{title}</p> : null}
        {children ? (
          <div className={cn("leading-6", title && "mt-0.5 opacity-90")}>
            {children}
          </div>
        ) : null}
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
  className,
}: {
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "grid-backdrop rounded-2xl border border-dashed border-line-strong px-6 py-14 text-center",
        className,
      )}
    >
      <h2 className="text-base font-semibold text-foreground">{title}</h2>
      {description ? (
        <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-muted">
          {description}
        </p>
      ) : null}
      {action ? (
        <div className="mt-6 flex flex-wrap items-center justify-center gap-2">
          {action}
        </div>
      ) : null}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={cn(
        "animate-shimmer rounded-lg bg-surface-2",
        className,
      )}
    />
  );
}

/** Thin indeterminate/determinate bar used for evaluation progress. */
export function ProgressBar({
  value,
  className,
}: {
  /** 0–1. Omit for an indeterminate sweep. */
  value?: number | null;
  className?: string;
}) {
  const determinate = typeof value === "number" && Number.isFinite(value);
  return (
    <div
      className={cn(
        "relative h-1 w-full overflow-hidden rounded-full bg-surface-3",
        className,
      )}
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={
        determinate ? Math.round(Math.min(1, Math.max(0, value)) * 100) : undefined
      }
    >
      {determinate ? (
        <div
          className="h-full rounded-full bg-brand transition-[width] duration-500"
          style={{ width: `${Math.min(100, Math.max(0, value * 100))}%` }}
        />
      ) : (
        <div className="absolute inset-y-0 w-1/3 animate-sweep rounded-full bg-brand" />
      )}
    </div>
  );
}
