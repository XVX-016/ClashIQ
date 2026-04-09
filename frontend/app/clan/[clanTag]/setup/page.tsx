import { SetupClient } from "@/components/pages/SetupClient";

export default function ClanSetupPage({ params }: { params: { clanTag: string } }) {
  return <SetupClient clanTag={params.clanTag} />;
}
