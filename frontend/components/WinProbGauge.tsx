function gaugeColor(value: number) {
  if (value < 40) {
    return "#dc2626";
  }
  if (value < 60) {
    return "#d97706";
  }
  return "#16a34a";
}

function polarToCartesian(cx: number, cy: number, radius: number, angleDeg: number) {
  const radians = ((angleDeg - 180) * Math.PI) / 180;
  return {
    x: cx + radius * Math.cos(radians),
    y: cy + radius * Math.sin(radians),
  };
}

function describeArc(cx: number, cy: number, radius: number, endAngle: number) {
  const start = polarToCartesian(cx, cy, radius, 0);
  const end = polarToCartesian(cx, cy, radius, endAngle);
  const largeArcFlag = endAngle > 180 ? 1 : 0;
  return `M ${start.x} ${start.y} A ${radius} ${radius} 0 ${largeArcFlag} 0 ${end.x} ${end.y}`;
}

export function WinProbGauge({ value }: { value: number }) {
  const clamped = Math.max(0, Math.min(100, value));
  const endAngle = (clamped / 100) * 180;
  const stroke = gaugeColor(clamped);

  return (
    <div className="card-panel rounded-[1.75rem] p-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.24em] text-slate-500">Win Probability</p>
          <h2 className="mt-2 text-4xl font-semibold text-slate-900">{clamped.toFixed(1)}%</h2>
          <p className="mt-2 max-w-xs text-sm leading-6 text-slate-600">
            Home-side live win probability, updated from the latest forecast run.
          </p>
        </div>
      </div>
      <div className="mt-6 flex justify-center">
        <svg viewBox="0 0 240 150" className="w-full max-w-sm">
          <path d={describeArc(120, 120, 88, 180)} fill="none" stroke="#e2e8f0" strokeWidth="18" strokeLinecap="round" />
          <path d={describeArc(120, 120, 88, endAngle)} fill="none" stroke={stroke} strokeWidth="18" strokeLinecap="round" />
          <text x="24" y="128" className="fill-slate-400 text-xs">0%</text>
          <text x="190" y="128" className="fill-slate-400 text-xs">100%</text>
          <text x="120" y="88" textAnchor="middle" className="fill-slate-900 text-[1.6rem] font-semibold">
            {Math.round(clamped)}%
          </text>
          <text x="120" y="110" textAnchor="middle" className="fill-slate-500 text-xs uppercase tracking-[0.18em]">
            home edge
          </text>
        </svg>
      </div>
    </div>
  );
}
