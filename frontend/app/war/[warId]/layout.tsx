import type { ReactNode } from "react";

import { WarNav } from "@/components/WarNav";

export default function WarLayout({ children, params }: { children: ReactNode; params: { warId: string } }) {
  const warId = decodeURIComponent(params.warId);

  return (
    <div className="space-y-5">
      <section className="card-panel rounded-[2rem] p-6 sm:p-7">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.24em] text-slate-500">War Workspace</p>
            <h1 className="mt-3 text-2xl font-semibold text-slate-900 sm:text-3xl">{warId}</h1>
            <p className="mt-2 text-sm text-slate-600">Forecast, swing analysis, and roster pressure for the same ingested war id.</p>
          </div>
          <WarNav warId={warId} />
        </div>
      </section>
      {children}
    </div>
  );
}
