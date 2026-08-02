import { redirect } from "next/navigation";

/** Spec §22 — v1 UI retired; middleware also redirects. */
export default function AdminPage() {
  redirect("/v3/admin/evidence");
}
