import type { WarRosterMember } from "@/lib/api";

function LadderColumn({ title, members, valueKey, accent }: { title: string; members: WarRosterMember[]; valueKey: "offense_rating" | "defense_rating"; accent: string }) {
  const topValue = Math.max(...members.map((member) => member[valueKey] || 0), 1);

  return (
    <div className="card-panel rounded-[1.75rem] p-6">
      <p className="text-xs font-semibold uppercase tracking-[0.24em] text-slate-500">{title}</p>
      <div className="mt-5 space-y-4">
        {members.map((member, index) => {
          const value = member[valueKey] || 0;
          const width = `${Math.max((value / topValue) * 100, 8)}%`;
          return (
            <div key={`${member.player_tag}-${valueKey}`}>
              <div className="flex items-center justify-between gap-3 text-sm">
                <div>
                  <p className="font-semibold text-slate-900">#{index + 1} {member.name || member.player_tag}</p>
                  <p className="text-xs text-slate-500">TH{member.town_hall_level} Â· Pos {member.map_position}</p>
                </div>
                <span className="font-semibold text-slate-700">{value.toFixed(0)}</span>
              </div>
              <div className="mt-2 h-3 rounded-full bg-slate-100">
                <div className={`h-3 rounded-full ${accent}`} style={{ width }} />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function OffenseDefenseLadder({ homeOffense, opponentDefense }: { homeOffense: WarRosterMember[]; opponentDefense: WarRosterMember[] }) {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <LadderColumn title="Home Offense Ladder" members={homeOffense} valueKey="offense_rating" accent="bg-gradient-to-r from-emerald-500 to-emerald-300" />
      <LadderColumn title="Opponent Defense Ladder" members={opponentDefense} valueKey="defense_rating" accent="bg-gradient-to-r from-orange-500 to-amber-300" />
    </div>
  );
}
