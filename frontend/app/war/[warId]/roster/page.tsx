import { RosterClient } from "@/components/pages/RosterClient";

export default function RosterPage({ params }: { params: { warId: string } }) {
  return <RosterClient warId={decodeURIComponent(params.warId)} />;
}
