"use client";

import { useCallback, useMemo } from "react";

import { ErrorPanel } from "@/components/ErrorPanel";
import { PanelSkeleton } from "@/components/LoadingSkeleton";
import { OffenseDefenseLadder } from "@/components/OffenseDefenseLadder";
import { THDistribution, type THDistributionRow } from "@/components/THDistribution";
import { usePollingResource } from "@/hooks/usePollingResource";
import { getWarRoster } from "@/lib/api";

export function RosterClient({ warId }: { warId: string }) {
  const fetchRoster = useCallback(() => getWarRoster(warId), [warId]);
  const resource = usePollingResource(fetchRoster, 30000);

  const thDistribution = useMemo<THDistributionRow[]>(() => {
    if (!resource.data) {
      return [];
    }
    const buckets = new Map<number, THDistributionRow>();
    for (const member of resource.data.home.members) {
      const current = buckets.get(member.town_hall_level) || { townHall: `TH${member.town_hall_level}`, home: 0, opponent: 0 };
      current.home += 1;
      buckets.set(member.town_hall_level, current);
    }
    for (const member of resource.data.opponent.members) {
      const current = buckets.get(member.town_hall_level) || { townHall: `TH${member.town_hall_level}`, home: 0, opponent: 0 };
      current.opponent += 1;
      buckets.set(member.town_hall_level, current);
    }
    return [...buckets.values()].sort((left, right) => Number(left.townHall.replace("TH", "")) - Number(right.townHall.replace("TH", "")));
  }, [resource.data]);

  const homeOffense = useMemo(
    () => (resource.data?.home.members || []).slice().sort((left, right) => right.offense_rating - left.offense_rating),
    [resource.data],
  );
  const opponentDefense = useMemo(
    () => (resource.data?.opponent.members || []).slice().sort((left, right) => right.defense_rating - left.defense_rating),
    [resource.data],
  );

  if (resource.isLoading && !resource.data) {
    return (
      <div className="space-y-4">
        <PanelSkeleton className="h-[24rem]" lines={5} />
        <PanelSkeleton className="h-[30rem]" lines={8} />
      </div>
    );
  }

  if (resource.error && !resource.data) {
    return <ErrorPanel message={resource.error.message} onRetry={resource.retry} title="Roster view unavailable" />;
  }

  return (
    <div className="space-y-4">
      {resource.error ? <ErrorPanel title="Live sync error" message={resource.error.message} onRetry={resource.retry} /> : null}
      <THDistribution data={thDistribution} />
      <OffenseDefenseLadder homeOffense={homeOffense} opponentDefense={opponentDefense} />
    </div>
  );
}
