import { redirect } from "next/navigation";

import { PortfolioHistoryView } from "@/components/v3/PortfolioHistoryView";
import { V3Shell } from "@/components/v3/V3Shell";
import { fetchMe } from "@/lib/api";

type Props = {
  params: Promise<{ id: string }>;
};

export default async function V3PortfolioHistoryPage({ params }: Props) {
  const { id } = await params;

  let user;
  try {
    user = await fetchMe();
  } catch {
    redirect("/login");
  }

  return (
    <V3Shell user={user} title="Snapshot history" portfolioId={id}>
      <PortfolioHistoryView portfolioId={id} />
    </V3Shell>
  );
}
