"use client";

import { useCallback, useMemo } from "react";

import { ErrorPanel } from "@/components/ErrorPanel";
import { LiveRefresh } from "@/components/LiveRefresh";
import { PanelSkeleton } from "@/components/LoadingSkeleton";
import { SwingTable, type SwingRow } from "@/components/SwingTable";
import { usePollingResource } from "@/hooks/usePollingResource";
import { getWarForecast, getWarMatchups, getWarRoster, type WarMatchup, type WarRosterMember } from "@/lib/api";

function keyForPair(attackerTag: string, defenderTag: string) {
  return `${attackerTag.toUpperCase()}::${defenderTag.toUpperCase()}`;
}

export function ImpactClient({ warId }: { warId: string }) {
  const fetchImpact = useCallback(
    async () => {
      const [forecast, matchups, roster] = await Promise.all([
        getWarForecast(warId, "montecarlo-v1"),
        getWarMatchups(warId, "montecarlo-v1"),
        getWarRoster(warId),
      ]);
      return { forecast, matchups, roster };
    },
    [warId],
  );
  const resource = usePollingResource(fetchImpact, 30000);

  const rows = useMemo<SwingRow[]>(() => {
    if (!resource.data) {
      return [];
    }
    const memberMap = new Map<string, WarRosterMember>();
    for (const member of resource.data.roster.home.members) {
      memberMap.set(member.player_tag.toUpperCase(), member);
    }
    for (const member of resource.data.roster.opponent.members) {
      memberMap.set(member.player_tag.toUpperCase(), member);
    }

    const matchupMap = new Map<string, WarMatchup>();
    for (const matchup of [...resource.data.matchups.home_matchups, ...resource.data.matchups.opp_matchups]) {
      matchupMap.set(keyForPair(matchup.attacker_tag, matchup.defender_tag), matchup);
    }

    return (resource.data.forecast.swing_attacks || [])
      .map((item) => {
        const attacker = memberMap.get(item.attacker_tag.toUpperCase());
        const defender = memberMap.get(item.defender_tag.toUpperCase());
        const matchup = matchupMap.get(keyForPair(item.attacker_tag, item.defender_tag));
        return {
          attackerName: attacker?.name || item.attacker_tag,
          attackerTag: item.attacker_tag,
          townHallLevel: attacker?.town_hall_level || 0,
          targetPosition: defender?.map_position || 0,
          p3: matchup?.p3 || 0,
          deltaWinProb: item.delta_win_prob,
        } satisfies SwingRow;
      })
      .sort((left, right) => Math.abs(right.deltaWinProb) - Math.abs(left.deltaWinProb));
  }, [resource.data]);

  if (resource.isLoading && !resource.data) {
    return (
      <div className="space-y-4">
        <PanelSkeleton className="h-20" lines={2} />
        <PanelSkeleton className="h-[34rem]" lines={8} />
      </div>
    );
  }

  if (resource.error && !resource.data) {
    return <ErrorPanel message={resource.error.message} onRetry={resource.retry} title="Impact board unavailable" />;
  }

  return (
    <div className="space-y-4">
      {resource.error ? <ErrorPanel title="Live sync error" message={resource.error.message} onRetry={resource.retry} /> : null}
      <LiveRefresh isRefreshing={resource.isRefreshing} lastUpdated={resource.lastUpdated} onRefresh={resource.retry} />
      <SwingTable rows={rows} />
    </div>
  );
}
