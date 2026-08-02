"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/components/ui";

export type NavItem = { href: string; label: string };

/**
 * Horizontal tab nav with an active underline. Scrolls horizontally on narrow
 * viewports rather than wrapping, so the header height stays fixed.
 */
export function AppNav({ items }: { items: NavItem[] }) {
  const pathname = usePathname();

  return (
    <nav
      aria-label="Portfolio sections"
      className="-mb-px flex items-center gap-1 overflow-x-auto"
    >
      {items.map((item) => {
        const active =
          pathname === item.href ||
          (item.href !== "/v3/dashboard" && pathname.startsWith(item.href));
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "relative whitespace-nowrap border-b-2 px-3 py-2.5 text-sm font-medium transition-colors",
              active
                ? "border-foreground text-foreground"
                : "border-transparent text-muted hover:text-foreground",
            )}
          >
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
