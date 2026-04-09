import { ForecastClient } from "@/components/pages/ForecastClient";

export default function ForecastPage({ params }: { params: { warId: string } }) {
  return <ForecastClient warId={decodeURIComponent(params.warId)} />;
}
