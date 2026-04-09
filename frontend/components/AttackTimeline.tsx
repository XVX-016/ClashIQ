import type { WarAttack } from "@/lib/api";

const STAR_COLORS: Record<number, string> = {
  0: "bg-slate-300 text-slate-700",
  1: "bg-yellow-200 text-yellow-900",
  2: "bg-orange-200 text-orange-900",
  3: "bg-emerald-200 text-emerald-900",
};

export function AttackTimeline({ attacks }: { attacks: WarAttack[] }) {
  return (
    <div className="card-panel rounded-[1.75rem] p-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.24em] text-slate-500">Attack Timeline</p>
          <p className="mt-2 text-sm text-slate-600">Completed attacks in chronological order, color-coded by star result.</p>
        </div>
        <span className="status-pill rounded-full px-3 py-1 text-xs font-medium text-slate-600">{attacks.length} attacks</span>
      </div>
      <div className="mt-5 overflow-x-auto pb-2">
        <div className="flex min-w-max items-center gap-3">
          {attacks.length ? (
            attacks.map((attack, index) => {
              const stars = Math.max(0, Math.min(3, attack.stars || 0));
              return (
                <div key={`${attack.attacker_tag}-${attack.defender_tag}-${attack.attack_order ?? index}`} className="flex items-center gap-3">
                  <div className={`min-w-[10rem] rounded-2xl px-4 py-3 ${STAR_COLORS[stars]}`}>
                    <p className="text-xs font-semibold uppercase tracking-[0.18em]">#{attack.attack_order ?? index + 1}</p>
                    <p className="mt-1 text-sm font-semibold">{attack.attacker_tag}</p>
                    <p className="text-xs opacity-80">vs {attack.defender_tag}</p>
                    <p className="mt-2 text-sm font-medium">{stars} star, {attack.destruction.toFixed(0)}%</p>
                  </div>
                  {index < attacks.length - 1 ? <div className="h-[2px] w-8 rounded-full bg-slate-300" /> : null}
                </div>
              );
            })
          ) : (
            <div className="rounded-2xl border border-dashed border-slate-300 px-4 py-8 text-sm text-slate-500">
              No completed attacks yet.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
