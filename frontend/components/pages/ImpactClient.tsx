"use client";

import { useCallback, useMemo } from "react";

import { ErrorPanel } from "@/components/ErrorPanel";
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
          attackerTownHall: attacker?.town_hall_level || 0,
          targetPosition: defender?.map_position || 0,
          defenderTownHall: defender?.town_hall_level || 0,
          p3: matchup?.p3 || 0,
          deltaWinProb: item.delta_win_prob,
        } satisfies SwingRow;
      })
      .sort((left, right) => Math.abs(right.deltaWinProb) - Math.abs(left.deltaWinProb));
  }, [resource.data]);

  const highlight = useMemo(() => {
    const positive = rows.filter((row) => row.deltaWinProb > 0).sort((left, right) => right.deltaWinProb - left.deltaWinProb);
    return positive[0] || rows[0] || null;
  }, [rows]);

  if (resource.isLoading && !resource.data) {
    return (
      <div className="mx-auto flex w-full max-w-[920px] flex-col gap-4 px-6 py-6">
        <PanelSkeleton className="h-24" lines={2} />
        <PanelSkeleton className="h-40" lines={4} />
        <PanelSkeleton className="h-[34rem]" lines={8} />
      </div>
    );
  }

  if (resource.error && !resource.data) {
    return (
      <div className="mx-auto w-full max-w-[920px] px-6 py-6">
        <ErrorPanel message={resource.error.message} onRetry={resource.retry} title="Impact board unavailable" />
      </div>
    );
  }

  return (
    <div className="mx-auto flex w-full max-w-[920px] flex-col gap-4 px-6 py-6">
      {resource.error ? <ErrorPanel title="Live sync error" message={resource.error.message} onRetry={resource.retry} /> : null}

      <div>
        <h1 className="coc-title text-[32px]">Swing board</h1>
        <p className="mt-2 text-sm text-[var(--coc-stone-light)]">Attacks that matter most</p>
      </div>

      {highlight ? (
        <div
          className="coc-card"
          style={{
            borderColor: "var(--coc-gold)",
            boxShadow:
              "0 0 0 1px rgba(245,200,66,0.5), inset 0 1px 0 rgba(255,230,128,0.15), 0 8px 24px rgba(0,0,0,0.55)",
          }}
        >
          <div className="text-sm uppercase tracking-[0.22em] text-[var(--coc-parchment-dark)]">Most important attack</div>
          <div className="coc-title mt-3 text-[30px]">
            {highlight.attackerName} vs Base #{highlight.targetPosition}
          </div>
          <div className="coc-title mt-2 text-[22px]" style={{ color: highlight.deltaWinProb >= 0 ? "var(--coc-green)" : "var(--coc-red)" }}>
            {highlight.deltaWinProb >= 0 ? "+" : ""}
            {(highlight.deltaWinProb * 100).toFixed(0)}% win chance if tripled
          </div>
        </div>
      ) : null}

      <SwingTable rows={rows} />
    </div>
  );
}
