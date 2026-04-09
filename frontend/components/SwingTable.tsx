export type SwingRow = {
  attackerName: string;
  attackerTag: string;
  townHallLevel: number;
  targetPosition: number;
  p3: number;
  deltaWinProb: number;
};

export function SwingTable({ rows }: { rows: SwingRow[] }) {
  return (
    <div className="card-panel rounded-[1.75rem] overflow-hidden">
      <div className="border-b border-slate-200/70 px-6 py-5">
        <p className="text-xs font-semibold uppercase tracking-[0.24em] text-slate-500">Swing Board</p>
        <p className="mt-2 text-sm text-slate-600">Highest-leverage remaining attacks, ordered by impact on home win probability.</p>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-slate-50/80 text-slate-500">
            <tr>
              <th className="px-6 py-3 font-medium">Attacker</th>
              <th className="px-6 py-3 font-medium">TH</th>
              <th className="px-6 py-3 font-medium">Target Position</th>
              <th className="px-6 py-3 font-medium">P(3 star)</th>
              <th className="px-6 py-3 font-medium">Delta Win Prob</th>
            </tr>
          </thead>
          <tbody>
            {rows.length ? (
              rows.map((row) => {
                const highlight = row.deltaWinProb > 0.05 ? "bg-emerald-50/80" : row.deltaWinProb < -0.05 ? "bg-red-50/80" : "bg-white/60";
                return (
                  <tr key={`${row.attackerTag}-${row.targetPosition}`} className={`${highlight} border-t border-slate-200/60`}>
                    <td className="px-6 py-4">
                      <p className="font-semibold text-slate-900">{row.attackerName}</p>
                      <p className="text-xs text-slate-500">{row.attackerTag}</p>
                    </td>
                    <td className="px-6 py-4 font-medium text-slate-700">TH{row.townHallLevel}</td>
                    <td className="px-6 py-4 text-slate-700">#{row.targetPosition}</td>
                    <td className="px-6 py-4 text-slate-700">{(row.p3 * 100).toFixed(1)}%</td>
                    <td className={`px-6 py-4 font-semibold ${row.deltaWinProb >= 0 ? "text-emerald-700" : "text-red-700"}`}>
                      {(row.deltaWinProb * 100).toFixed(1)}%
                    </td>
                  </tr>
                );
              })
            ) : (
              <tr>
                <td colSpan={5} className="px-6 py-10 text-center text-slate-500">
                  No swing attacks available yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
