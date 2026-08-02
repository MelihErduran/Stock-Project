"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useState } from "react";

import { AuthLayout } from "@/components/auth/AuthLayout";
import { Alert, Button, Spinner } from "@/components/ui";
import { signup } from "@/lib/api";

function SignupForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextPath = searchParams.get("next") ?? "/v3/onboarding";

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await signup({ name, email, password });
      router.push(nextPath.startsWith("/") ? nextPath : "/v3/onboarding");
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Signup failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout
      eyebrow="Get started · free"
      title="Create your account"
      subtitle="Upload your positions and get a daily multi-horizon research brief."
      footer={
        <p className="text-center text-sm text-muted">
          Already have an account?{" "}
          <Link
            href={`/login?next=${encodeURIComponent(nextPath)}`}
            className="font-medium text-brand underline underline-offset-2"
          >
            Sign in
          </Link>
        </p>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <label className="block">
          <span className="field-label">Name</span>
          <input
            type="text"
            required
            autoComplete="name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="field"
            placeholder="Alex Rivera"
          />
        </label>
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
            minLength={8}
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="field"
            placeholder="At least 8 characters"
          />
          <span className="mt-1.5 block text-xs text-subtle">
            Minimum 8 characters.
          </span>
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
          {loading ? "Creating account…" : "Create free account"}
        </Button>
      </form>
    </AuthLayout>
  );
}

export default function SignupPage() {
  return (
    <Suspense
      fallback={
        <div className="px-6 py-16 text-center text-sm text-muted">Loading…</div>
      }
    >
      <SignupForm />
    </Suspense>
  );
}
