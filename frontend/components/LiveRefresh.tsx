"use client";

type LiveRefreshProps = {
  isRefreshing: boolean;
  intervalMs?: number;
  lastUpdated: Date | null;
  onRefresh: () => void | Promise<void>;
};

export function LiveRefresh({ isRefreshing, intervalMs = 30000, lastUpdated, onRefresh }: LiveRefreshProps) {
  return (
    <div className="card-panel rounded-[1.5rem] px-4 py-3">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-3 text-sm text-slate-600">
          <span className="status-pill rounded-full px-3 py-1 font-medium">
            {isRefreshing ? "Refreshing live forecast..." : "Live refresh active"}
          </span>
          <span>Polling every {Math.round(intervalMs / 1000)}s</span>
          <span>
            {lastUpdated ? `Last updated ${lastUpdated.toLocaleTimeString()}` : "Waiting for first sync"}
          </span>
        </div>
        <button
          className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
          onClick={() => void onRefresh()}
          type="button"
        >
          Refresh now
        </button>
      </div>
    </div>
  );
}
