import { ImpactClient } from "@/components/pages/ImpactClient";

export default function ImpactPage({ params }: { params: { warId: string } }) {
  return <ImpactClient warId={decodeURIComponent(params.warId)} />;
}
