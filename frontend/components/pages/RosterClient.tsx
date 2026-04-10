"use client";

import { useCallback, useMemo } from "react";

import { ErrorPanel } from "@/components/ErrorPanel";
import { PanelSkeleton } from "@/components/LoadingSkeleton";
import { OffenseDefenseLadder } from "@/components/OffenseDefenseLadder";
import { THDistribution, type THDistributionRow } from "@/components/THDistribution";
import { usePollingResource } from "@/hooks/usePollingResource";
import { getWarRoster } from "@/lib/api";

function vulnerabilityReason(townHallLevel: number, avgTownHall: number, defenseRating: number, avgDefenseRating: number) {
  const gap = townHallLevel - Math.round(avgTownHall);
  if (gap <= -1) {
    return `TH gap: ${gap}`;
  }
  if (defenseRating < avgDefenseRating * 0.9) {
    return "Low heroes";
  }
  return "Low defense rating";
}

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

  const vulnerabilities = useMemo(() => {
    const opponentMembers = resource.data?.opponent.members || [];
    if (!opponentMembers.length) {
      return [];
    }
    const avgTownHall =
      opponentMembers.reduce((total, member) => total + member.town_hall_level, 0) / Math.max(opponentMembers.length, 1);
    const avgDefenseRating =
      opponentMembers.reduce((total, member) => total + member.defense_rating, 0) / Math.max(opponentMembers.length, 1);

    return opponentMembers
      .slice()
      .sort((left, right) => left.defense_rating - right.defense_rating)
      .slice(0, 3)
      .map((member) => ({
        name: member.name,
        townHallLevel: member.town_hall_level,
        defenseRating: member.defense_rating,
        reason: vulnerabilityReason(member.town_hall_level, avgTownHall, member.defense_rating, avgDefenseRating),
      }));
  }, [resource.data]);

  if (resource.isLoading && !resource.data) {
    return (
      <div className="mx-auto flex w-full max-w-[920px] flex-col gap-4 px-6 py-6">
        <PanelSkeleton className="h-[24rem]" lines={5} />
        <div className="grid gap-4 lg:grid-cols-2">
          <PanelSkeleton className="h-[30rem]" lines={8} />
          <PanelSkeleton className="h-[30rem]" lines={8} />
        </div>
        <PanelSkeleton className="h-56" lines={5} />
      </div>
    );
  }

  if (resource.error && !resource.data) {
    return (
      <div className="mx-auto w-full max-w-[920px] px-6 py-6">
        <ErrorPanel message={resource.error.message} onRetry={resource.retry} title="Roster view unavailable" />
      </div>
    );
  }

  const roster = resource.data!;

  return (
    <div className="mx-auto flex w-full max-w-[920px] flex-col gap-4 px-6 py-6">
      {resource.error ? <ErrorPanel title="Live sync error" message={resource.error.message} onRetry={resource.retry} /> : null}

      <THDistribution data={thDistribution} />

      <OffenseDefenseLadder
        homeName={roster.home.name}
        opponentName={roster.opponent.name}
        homeOffense={homeOffense}
        opponentDefense={opponentDefense}
      />

      <div
        className="coc-card"
        style={{
          borderColor: "rgba(192,57,43,0.65)",
          boxShadow:
            "0 0 0 1px rgba(192,57,43,0.3), inset 0 1px 0 rgba(255,230,128,0.12), 0 8px 24px rgba(0,0,0,0.55)",
        }}
      >
        <h2 className="coc-title text-[24px]" style={{ color: "var(--coc-red)" }}>
          Vulnerabilities
        </h2>
        <div className="mt-5 space-y-3">
          {vulnerabilities.map((member) => (
            <div
              key={`${member.name}-${member.townHallLevel}`}
              className="flex items-center justify-between gap-4 rounded-xl bg-black/15 px-4 py-3"
            >
              <div className="min-w-0">
                <div className="truncate font-semibold text-[var(--coc-parchment)]">{member.name}</div>
                <div className="mt-1 text-sm text-[var(--coc-parchment-dark)]">{member.reason}</div>
              </div>
              <div className="flex items-center gap-3">
                <span className="coc-th-badge">TH{member.townHallLevel}</span>
                <span className="text-sm font-semibold text-[var(--coc-parchment)]">{member.defenseRating.toFixed(0)}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
