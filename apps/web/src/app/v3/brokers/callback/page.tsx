"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Alert, ButtonLink, Card, Spinner } from "@/components/ui";
import { fetchBrokerConnections } from "@/lib/api";

export default function BrokerCallbackPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState("Connecting Robinhood…");

  useEffect(() => {
    let cancelled = false;
    let attempts = 0;

    const poll = async () => {
      try {
        const connections = await fetchBrokerConnections();
        if (cancelled) return;
        const active = connections.find((c) => c.status === "active");
        if (active) {
          setStatus("Connected. Redirecting…");
          const target = active.portfolio_id
            ? `/v3/portfolios/${active.portfolio_id}/settings`
            : "/v3/dashboard";
          router.replace(target);
          return;
        }
        const broken = connections.find((c) => c.status === "broken");
        if (broken) {
          setError(
            broken.last_sync_error ||
              "Connection looks broken. Try reconnecting from Settings.",
          );
          return;
        }
        attempts += 1;
        if (attempts >= 40) {
          setError(
            "Still waiting for SnapTrade to finish linking. Check Settings in a moment.",
          );
          return;
        }
        setStatus("Waiting for Robinhood confirmation…");
        window.setTimeout(() => {
          void poll();
        }, 1500);
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Failed to check connection",
          );
        }
      }
    };

    void poll();
    return () => {
      cancelled = true;
    };
  }, [router]);

  return (
    <main className="mx-auto flex min-h-[70vh] max-w-lg flex-col justify-center px-4 py-16">
      <Card className="space-y-4 text-center">
        <h1 className="text-xl font-semibold text-foreground">
          Linking Robinhood
        </h1>
        {error ? (
          <Alert tone="error" title="Link incomplete">
            {error}
          </Alert>
        ) : (
          <p className="inline-flex items-center justify-center gap-2 text-sm text-muted">
            <Spinner />
            {status}
          </p>
        )}
        <div className="flex justify-center gap-2 pt-2">
          <ButtonLink href="/v3/dashboard" variant="outline" size="sm">
            Dashboard
          </ButtonLink>
          <Link
            href="/v3/dashboard"
            className="text-xs text-muted underline underline-offset-2"
          >
            Skip for now
          </Link>
        </div>
      </Card>
    </main>
  );
}
