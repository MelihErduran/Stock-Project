import { redirect } from "next/navigation";

import { PortfolioSettingsView } from "@/components/v3/PortfolioSettingsView";
import { V3Shell } from "@/components/v3/V3Shell";
import { fetchMe } from "@/lib/api";

type Props = {
  params: Promise<{ id: string }>;
};

export default async function V3PortfolioSettingsPage({ params }: Props) {
  const { id } = await params;

  let user;
  try {
    user = await fetchMe();
  } catch {
    redirect("/login");
  }

  return (
    <V3Shell user={user} title="Portfolio settings" portfolioId={id}>
      <PortfolioSettingsView portfolioId={id} />
    </V3Shell>
  );
}
