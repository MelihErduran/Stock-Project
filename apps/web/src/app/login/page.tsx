"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useState } from "react";

import { AuthLayout } from "@/components/auth/AuthLayout";
import { Alert, Button, Spinner } from "@/components/ui";
import { login } from "@/lib/api";

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const isDemo = searchParams.get("demo") === "1";
  const nextPath = searchParams.get("next") ?? "/dashboard";

  const [email, setEmail] = useState(isDemo ? "demo@signalos.app" : "");
  const [password, setPassword] = useState(isDemo ? "DemoSignal2026!" : "");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const user = await login({ email, password });
      const destination = user.onboarding_completed
        ? nextPath
        : nextPath.startsWith("/v3")
          ? nextPath
          : "/v3/onboarding";
      router.push(destination);
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout
      eyebrow="Welcome back"
      title="Sign in"
      subtitle="Pick up your daily portfolio brief where you left it."
      footer={
        <div className="space-y-2 text-center text-sm">
          <p className="text-muted">
            No account?{" "}
            <Link
              href={`/signup?next=${encodeURIComponent(nextPath)}`}
              className="font-medium text-brand underline underline-offset-2"
            >
              Create one
            </Link>
          </p>
          <p>
            <Link
              href="/v3/demo"
              className="text-xs text-subtle underline underline-offset-2 hover:text-foreground"
            >
              Or browse the demo portfolio
            </Link>
          </p>
        </div>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <label className="block">
          <span className="field-label">Email</span>
          <input
            type="email"
            required
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="field"
            placeholder="you@example.com"
          />
        </label>
        <label className="block">
          <span className="field-label">Password</span>
          <input
            type="password"
            required
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="field"
            placeholder="••••••••"
          />
        </label>

        {error ? <Alert tone="error">{error}</Alert> : null}

        <Button
          type="submit"
          variant="accent"
          size="lg"
          disabled={loading}
          className="w-full"
        >
          {loading ? <Spinner /> : null}
          {loading ? "Signing in…" : "Sign in"}
        </Button>
      </form>
    </AuthLayout>
  );
}

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}
