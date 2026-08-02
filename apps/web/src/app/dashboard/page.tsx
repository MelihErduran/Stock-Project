import { redirect } from "next/navigation";

/** Spec §22 — v1 UI retired; middleware also redirects. */
export default function DashboardPage() {
  redirect("/v3/dashboard");
}
