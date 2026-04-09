"use client";

import { useCallback, useMemo } from "react";

import { AttackTimeline } from "@/components/AttackTimeline";
import { ErrorPanel } from "@/components/ErrorPanel";
import { LiveRefresh } from "@/components/LiveRefresh";
import { PanelSkeleton } from "@/components/LoadingSkeleton";
import { StarProjection } from "@/components/StarProjection";
import { WinProbGauge } from "@/components/WinProbGauge";
import { usePollingResource } from "@/hooks/usePollingResource";
import { getWarForecast } from "@/lib/api";

export function ForecastClient({ warId }: { warId: string }) {
  const fetchForecast = useCallback(() => getWarForecast(warId, "montecarlo-v1"), [warId]);
  const resource = usePollingResource(fetchForecast, 30000);

  const summary = useMemo(() => {
    if (!resource.data) {
      return null;
    }
    return [
      { label: "Model", value: resource.data.model_version },
      { label: "Confidence", value: resource.data.confidence },
      { label: "Attack source", value: resource.data.attack_model_source || "unknown" },
      { label: "Completed attacks", value: String(resource.data.completed_attacks?.length || 0) },
    ];
  }, [resource.data]);

  if (resource.isLoading && !resource.data) {
    return (
      <div className="space-y-4">
        <PanelSkeleton className="h-20" lines={2} />
        <div className="grid gap-4 xl:grid-cols-[1fr_1.2fr]">
          <PanelSkeleton className="h-[27rem]" lines={5} />
          <div className="space-y-4">
            <PanelSkeleton className="h-48" lines={4} />
            <PanelSkeleton className="h-72" lines={6} />
          </div>
        </div>
      </div>
    );
  }

  if (resource.error && !resource.data) {
    return <ErrorPanel message={resource.error.message} onRetry={resource.retry} title="Forecast unavailable" />;
  }

  const data = resource.data!;

  return (
    <div className="space-y-4">
      {resource.error ? <ErrorPanel title="Live sync error" message={resource.error.message} onRetry={resource.retry} /> : null}
      <LiveRefresh isRefreshing={resource.isRefreshing} lastUpdated={resource.lastUpdated} onRefresh={resource.retry} />
      <div className="grid gap-4 xl:grid-cols-[0.95fr_1.05fr]">
        <WinProbGauge value={data.win_prob_home * 100} />
        <div className="space-y-4">
          <StarProjection homeStars={data.exp_home_stars} oppStars={data.exp_opp_stars} />
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {summary?.map((item) => (
              <div key={item.label} className="card-panel rounded-[1.5rem] p-4">
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">{item.label}</p>
                <p className="mt-3 text-sm font-semibold text-slate-900">{item.value}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
      <AttackTimeline attacks={data.completed_attacks || []} />
    </div>
  );
}
