"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { logout } from "@/lib/api";
import { Button, Spinner } from "@/components/ui";

export function LogoutButton({ className }: { className?: string }) {
  const router = useRouter();
  const [loading, setLoading] = useState(false);

  async function handleLogout() {
    setLoading(true);
    try {
      await logout();
      router.push("/");
      router.refresh();
    } finally {
      setLoading(false);
    }
  }

  return (
    <Button
      type="button"
      variant="outline"
      size="sm"
      onClick={handleLogout}
      disabled={loading}
      className={className}
    >
      {loading ? <Spinner /> : null}
      {loading ? "Signing out…" : "Sign out"}
    </Button>
  );
}
