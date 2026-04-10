import { ReportClient } from "@/components/pages/ReportClient";

export default function ReportPage({ params }: { params: { warId: string } }) {
  return <ReportClient warId={decodeURIComponent(params.warId)} />;
}
