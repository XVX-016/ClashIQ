import Link from "next/link";

const starterExamples = [
  "regular:#ABC123:#XYZ789:20260407T120000.000Z",
  "cwl:#CLAN:#OPP:20260407T120000.000Z",
];

export default function HomePage() {
  return (
    <section className="grid gap-6 lg:grid-cols-[1.3fr_0.9fr]">
      <div className="card-panel rounded-[2rem] p-8 sm:p-10">
        <div className="max-w-3xl">
          <p className="text-xs font-semibold uppercase tracking-[0.3em] text-ember-700">Forecast Console</p>
          <h1 className="mt-4 text-4xl font-semibold leading-tight text-slate-900 sm:text-5xl">
            Predict the war before the final attack lands.
          </h1>
          <p className="mt-5 max-w-2xl text-base leading-7 text-slate-600 sm:text-lg">
            ClashIQ combines roster strength, live war state, and matchup probabilities into a single live board for forecast, impact, and roster pressure.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link className="rounded-full bg-slate-950 px-5 py-3 text-sm font-semibold text-white transition hover:bg-slate-800" href="/clan/new/setup">
              Set Up A Clan
            </Link>
            <Link className="rounded-full border border-slate-200 bg-white/80 px-5 py-3 text-sm font-semibold text-slate-700 transition hover:bg-white" href={`/war/${encodeURIComponent(starterExamples[0])}/forecast`}>
              Open Forecast Demo Route
            </Link>
          </div>
        </div>
      </div>
      <div className="space-y-5">
        <div className="card-panel rounded-[2rem] p-6">
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-slate-500">Routes</p>
          <div className="mt-4 space-y-3 text-sm text-slate-700">
            <Link className="block rounded-2xl border border-slate-200/80 bg-white/70 px-4 py-3 transition hover:bg-white" href={`/war/${encodeURIComponent(starterExamples[0])}/forecast`}>
              `/war/[warId]/forecast`
            </Link>
            <Link className="block rounded-2xl border border-slate-200/80 bg-white/70 px-4 py-3 transition hover:bg-white" href={`/war/${encodeURIComponent(starterExamples[0])}/impact`}>
              `/war/[warId]/impact`
            </Link>
            <Link className="block rounded-2xl border border-slate-200/80 bg-white/70 px-4 py-3 transition hover:bg-white" href={`/war/${encodeURIComponent(starterExamples[0])}/roster`}>
              `/war/[warId]/roster`
            </Link>
          </div>
        </div>
        <div className="card-panel rounded-[2rem] p-6">
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-slate-500">What You Need</p>
          <ul className="mt-4 space-y-3 text-sm leading-6 text-slate-600">
            <li>A running FastAPI backend at `NEXT_PUBLIC_API_BASE_URL`.</li>
            <li>An ingested clan and war so the pages can fetch live forecast and matchup data.</li>
            <li>Optional trained attack model artifact for Monte Carlo live forecasts.</li>
          </ul>
        </div>
      </div>
    </section>
  );
}
