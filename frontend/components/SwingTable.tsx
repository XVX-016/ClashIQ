export type SwingRow = {
  attackerName: string;
  attackerTag: string;
  attackerTownHall: number;
  targetPosition: number;
  defenderTownHall: number;
  p3: number;
  deltaWinProb: number;
};

function impactTone(value: number) {
  if (value > 0.03) {
    return "positive";
  }
  if (value < -0.03) {
    return "negative";
  }
  return "neutral";
}

function percentageBarColor(value: number) {
  if (value < 0.4) {
    return "var(--coc-red)";
  }
  if (value <= 0.6) {
    return "var(--coc-gold)";
  }
  return "var(--coc-green)";
}

function Arrow({ direction, color }: { direction: "up" | "down"; color: string }) {
  const d = direction === "up" ? "M6 11V2m0 0 4 4M6 2 2 6" : "M6 1v9m0 0 4-4M6 10 2 6";
  return (
    <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
      <path d={d} fill="none" stroke={color} strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function SwingTable({ rows }: { rows: SwingRow[] }) {
  return (
    <div className="coc-card overflow-hidden">
      <div className="overflow-x-auto">
        <table className="min-w-full text-left text-sm">
          <thead>
            <tr style={{ background: "var(--coc-brown-dark)", color: "var(--coc-gold)", fontFamily: "var(--font-coc-title)", fontSize: "13px", letterSpacing: "0.5px" }}>
              <th className="px-5 py-3">Attacker</th>
              <th className="px-5 py-3">TH</th>
              <th className="px-5 py-3">vs</th>
              <th className="px-5 py-3">Defender TH</th>
              <th className="px-5 py-3">3-star %</th>
              <th className="px-5 py-3">Win impact</th>
            </tr>
          </thead>
          <tbody>
            {rows.length ? (
              rows.map((row) => {
                const tone = impactTone(row.deltaWinProb);
                const impactColor =
                  tone === "positive" ? "var(--coc-green)" : tone === "negative" ? "var(--coc-red)" : "var(--coc-stone-light)";

                return (
                  <tr
                    key={`${row.attackerTag}-${row.targetPosition}`}
                    className="border-t border-[rgba(245,200,66,0.12)] transition hover:bg-[rgba(245,200,66,0.05)]"
                  >
                    <td className="px-5 py-4">
                      <div className="font-semibold text-[var(--coc-parchment)]">{row.attackerName}</div>
                    </td>
                    <td className="px-5 py-4 text-[var(--coc-parchment)]">TH{row.attackerTownHall}</td>
                    <td className="px-5 py-4 text-[var(--coc-parchment-dark)]">Base #{row.targetPosition}</td>
                    <td className="px-5 py-4 text-[var(--coc-parchment)]">TH{row.defenderTownHall}</td>
                    <td className="px-5 py-4">
                      <div className="min-w-[88px]">
                        <div className="mb-1 text-xs font-semibold text-[var(--coc-parchment)]">{(row.p3 * 100).toFixed(1)}%</div>
                        <div className="h-[6px] overflow-hidden rounded-[3px] bg-black/40">
                          <div
                            className="h-full rounded-[3px]"
                            style={{
                              width: `${Math.max(4, row.p3 * 100)}%`,
                              background: percentageBarColor(row.p3),
                            }}
                          />
                        </div>
                      </div>
                    </td>
                    <td className="px-5 py-4">
                      <div className="inline-flex items-center gap-2 font-bold" style={{ color: impactColor }}>
                        {tone === "positive" ? <Arrow direction="up" color={impactColor} /> : null}
                        {tone === "negative" ? <Arrow direction="down" color={impactColor} /> : null}
                        <span>
                          {row.deltaWinProb > 0 ? "+" : ""}
                          {(row.deltaWinProb * 100).toFixed(1)}%
                        </span>
                      </div>
                    </td>
                  </tr>
                );
              })
            ) : (
              <tr>
                <td colSpan={6} className="px-6 py-10 text-center text-[var(--coc-stone-light)]">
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
