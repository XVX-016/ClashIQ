function bandFor(value: number, std?: number | null) {
  const spread = typeof std === "number" ? std : Math.max(value * 0.1, 0.5);
  return {
    low: Math.max(0, value - spread),
    high: value + spread,
  };
}

type StarProjectionProps = {
  homeStars: number;
  oppStars: number;
  homeStd?: number | null;
  oppStd?: number | null;
};

export function StarProjection({ homeStars, oppStars, homeStd, oppStd }: StarProjectionProps) {
  const homeBand = bandFor(homeStars, homeStd);
  const oppBand = bandFor(oppStars, oppStd);

  const cards = [
    { label: "Home projected stars", value: homeStars, band: homeBand, accent: "from-emerald-500/25 to-emerald-200/40" },
    { label: "Opponent projected stars", value: oppStars, band: oppBand, accent: "from-amber-500/25 to-amber-200/40" },
  ];

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      {cards.map((card) => (
        <div key={card.label} className="card-panel rounded-[1.75rem] p-6">
          <p className="text-xs font-semibold uppercase tracking-[0.24em] text-slate-500">{card.label}</p>
          <div className="mt-4 flex items-end justify-between gap-4">
            <div>
              <p className="text-4xl font-semibold text-slate-900">{card.value.toFixed(1)}</p>
              <p className="mt-2 text-sm text-slate-600">
                Uncertainty band {card.band.low.toFixed(1)} to {card.band.high.toFixed(1)}
              </p>
            </div>
            <div className={`metric-bar h-16 w-24 rounded-2xl bg-gradient-to-r ${card.accent}`} />
          </div>
        </div>
      ))}
    </div>
  );
}
