import type { WarRosterMember } from "@/lib/api";

function trimName(name: string, maxLength = 14) {
  return name.length > maxLength ? `${name.slice(0, maxLength - 1)}…` : name;
}

function leftBorderForRank(rank: number) {
  if (rank === 0) {
    return "var(--coc-gold)";
  }
  if (rank === 1) {
    return "#C0C0C0";
  }
  if (rank === 2) {
    return "#CD7F32";
  }
  return "transparent";
}

function LadderColumn({
  title,
  members,
  valueKey,
  fill,
}: {
  title: string;
  members: WarRosterMember[];
  valueKey: "offense_rating" | "defense_rating";
  fill: string;
}) {
  const topValue = Math.max(...members.map((member) => member[valueKey] || 0), 1);

  return (
    <div className="coc-card">
      <h2 className="coc-title text-[24px]">{title}</h2>
      <div className="mt-5 space-y-3">
        {members.map((member, index) => {
          const value = member[valueKey] || 0;
          const width = `${Math.max((value / topValue) * 100, 6)}%`;
          return (
            <div
              key={`${member.player_tag}-${valueKey}`}
              className="rounded-xl bg-black/15 px-4 py-3"
              style={{ borderLeft: `3px solid ${leftBorderForRank(index)}` }}
            >
              <div className="flex items-center gap-3">
                <span className="min-w-[22px] text-sm font-bold text-[var(--coc-gold)]">{index + 1}</span>
                <span className="min-w-0 flex-1 truncate font-semibold text-[var(--coc-parchment)]">{trimName(member.name || member.player_tag)}</span>
                <span className="coc-th-badge">TH{member.town_hall_level}</span>
                <span className="min-w-[56px] text-right text-sm font-semibold text-[var(--coc-parchment)]">{value.toFixed(0)}</span>
              </div>
              <div className="mt-3 coc-bar-track">
                <div className="coc-bar-fill" style={{ width, background: fill }} />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function OffenseDefenseLadder({
  homeName,
  opponentName,
  homeOffense,
  opponentDefense,
}: {
  homeName: string;
  opponentName: string;
  homeOffense: WarRosterMember[];
  opponentDefense: WarRosterMember[];
}) {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <LadderColumn
        title={`${homeName} offense`}
        members={homeOffense}
        valueKey="offense_rating"
        fill="linear-gradient(90deg, var(--coc-green-dark), var(--coc-green))"
      />
      <LadderColumn
        title={`${opponentName} defense`}
        members={opponentDefense}
        valueKey="defense_rating"
        fill="linear-gradient(90deg, var(--coc-blue-dark), var(--coc-blue))"
      />
    </div>
  );
}
