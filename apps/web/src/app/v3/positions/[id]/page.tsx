import { redirect } from "next/navigation";

import { PositionDetailView } from "@/components/v3/PositionDetailView";
import { V3Shell } from "@/components/v3/V3Shell";
import { fetchMe, fetchV3PositionDetail } from "@/lib/api";

type Props = {
  params: Promise<{ id: string }>;
};

export default async function V3PositionPage({ params }: Props) {
  const { id } = await params;

  let user;
  try {
    user = await fetchMe();
  } catch {
    redirect("/login");
  }

  let portfolioId: string | undefined;
  try {
    const detail = await fetchV3PositionDetail(id);
    portfolioId = detail.portfolio_id;
  } catch {
    // Detail view handles 404 client-side if needed
  }

  return (
    <V3Shell user={user} title="Position detail" portfolioId={portfolioId}>
      <PositionDetailView positionId={id} />
    </V3Shell>
  );
}
