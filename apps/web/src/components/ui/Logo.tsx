import { cn } from "./cn";

/**
 * SignalOS mark — three ascending bars inside a rounded square, echoing the
 * 1D / 5D / 20D horizon triple used throughout the product.
 */
export function LogoMark({ className }: { className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "inline-flex size-7 shrink-0 items-center justify-center rounded-[9px] bg-foreground text-background",
        className,
      )}
    >
      <svg viewBox="0 0 24 24" className="size-4" aria-hidden="true">
        <rect x="4" y="14" width="3.6" height="6" rx="1.2" fill="currentColor" opacity="0.55" />
        <rect x="10.2" y="9" width="3.6" height="11" rx="1.2" fill="currentColor" opacity="0.8" />
        <rect x="16.4" y="4" width="3.6" height="16" rx="1.2" fill="currentColor" />
      </svg>
    </span>
  );
}

export function Wordmark({
  className,
  markClassName,
}: {
  className?: string;
  markClassName?: string;
}) {
  return (
    <span className={cn("inline-flex items-center gap-2", className)}>
      <LogoMark className={markClassName} />
      <span className="text-[15px] font-semibold tracking-[-0.01em] text-foreground">
        SignalOS
      </span>
    </span>
  );
}
