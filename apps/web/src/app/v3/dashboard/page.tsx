import { redirect } from "next/navigation";

import { V3Dashboard } from "@/components/v3/V3Dashboard";
import { V3Shell } from "@/components/v3/V3Shell";
import { fetchMe, fetchV3Portfolios } from "@/lib/api";
import type { V3PortfolioSummary } from "@/types/v3";

export default async function V3DashboardPage() {
  let user;
  try {
    user = await fetchMe();
  } catch {
    redirect("/login");
  }

  let portfolios: V3PortfolioSummary[] = [];
  let error: string | null = null;
  try {
    portfolios = await fetchV3Portfolios();
  } catch (err) {
    error =
      err instanceof Error ? err.message : "Unable to load portfolios from API";
  }

  return (
    <V3Shell
      user={user}
      error={error}
      portfolioId={portfolios[0]?.id}
    >
      <V3Dashboard portfolios={portfolios} />
    </V3Shell>
  );
}
