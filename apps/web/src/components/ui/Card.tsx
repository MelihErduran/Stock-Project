import type { HTMLAttributes, ReactNode } from "react";

import { cn } from "./cn";

type CardProps = HTMLAttributes<HTMLDivElement> & {
  as?: "div" | "section" | "article";
  /** Adds a hover lift — use only when the whole card is a link. */
  interactive?: boolean;
  padded?: boolean;
};

export function Card({
  as: Tag = "div",
  interactive = false,
  padded = true,
  className,
  children,
  ...rest
}: CardProps) {
  return (
    <Tag
      className={cn(
        "rounded-2xl border border-line bg-surface shadow-card",
        padded && "p-5",
        interactive &&
          "transition-all duration-200 hover:-translate-y-0.5 hover:border-line-strong hover:shadow-pop",
        className,
      )}
      {...rest}
    >
      {children}
    </Tag>
  );
}

export function CardHeader({
  title,
  hint,
  action,
  className,
}: {
  title: ReactNode;
  hint?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-wrap items-start justify-between gap-3",
        className,
      )}
    >
      <div className="min-w-0">
        <h3 className="text-sm font-semibold text-foreground">{title}</h3>
        {hint ? <p className="mt-1 text-xs text-muted">{hint}</p> : null}
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}

/** Small all-caps label used above metric groups and chart panels. */
export function Eyebrow({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <p
      className={cn(
        "text-[10px] font-semibold uppercase tracking-[0.16em] text-subtle",
        className,
      )}
    >
      {children}
    </p>
  );
}
