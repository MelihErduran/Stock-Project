import { redirect } from "next/navigation";

/** Spec §22 — v1 UI retired; middleware also redirects. */
export default function OnboardingPage() {
  redirect("/v3/onboarding");
}
