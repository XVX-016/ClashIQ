"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { ErrorPanel } from "@/components/ErrorPanel";
import { PanelSkeleton } from "@/components/LoadingSkeleton";
import { usePollingResource } from "@/hooks/usePollingResource";
import {
  getWarForecast,
  getWarRoster,
  ingestWar,
  type WarForecastResponse,
  type WarRosterMember,
  type WarRosterResponse,
} from "@/lib/api";

type ForecastBundle = {
  forecast: WarForecastResponse;
  roster: WarRosterResponse;
};

function gaugeColor(value: number) {
  if (value < 40) {
    return "var(--coc-red)";
  }
  if (value <= 60) {
    return "var(--coc-gold)";
  }
  return "var(--coc-green)";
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

function normalizeTag(tag: string | null | undefined) {
  return (tag || "").trim().toUpperCase();
}

function formatRelativeSeconds(totalSeconds: number) {
  if (totalSeconds < 60) {
    return `${totalSeconds}s ago`;
  }
  if (totalSeconds < 3600) {
    return `${Math.floor(totalSeconds / 60)}m ago`;
  }
  return `${Math.floor(totalSeconds / 3600)}h ago`;
}

function parseDate(value: string | null | undefined) {
  if (!value) {
    return null;
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

function Stars({ count, size = 20 }: { count: number; size?: number }) {
  const rounded = Math.max(0, Math.min(3, Math.round(count)));
  return (
    <span className="coc-stars" aria-hidden="true">
      {Array.from({ length: 3 }).map((_, index) => (
        <span
          key={index}
          className={`coc-star ${index < rounded ? "coc-star-filled" : "coc-star-empty"}`}
          style={{ width: size, height: size }}
        />
      ))}
    </span>
  );
}

function StateBadge({ state }: { state: string }) {
  if (state === "inWar") {
    return (
      <div className="inline-flex items-center gap-2 rounded-full border border-[rgba(39,174,96,0.35)] bg-[rgba(39,174,96,0.14)] px-3 py-1.5 text-sm font-bold text-[var(--coc-parchment)]">
        <span
          style={{
            width: 8,
            height: 8,
            borderRadius: "999px",
            background: "var(--coc-green)",
            animation: "pulse 1.5s ease-in-out infinite",
          }}
        />
        In War
      </div>
    );
  }

  if (state === "preparation") {
    return (
      <div className="inline-flex items-center rounded-full border border-[rgba(41,128,185,0.35)] bg-[rgba(41,128,185,0.16)] px-3 py-1.5 text-sm font-bold text-[var(--coc-parchment)]">
        Preparation
      </div>
    );
  }

  return (
    <div className="inline-flex items-center rounded-full border border-[rgba(139,115,85,0.45)] bg-[rgba(139,115,85,0.18)] px-3 py-1.5 text-sm font-bold text-[var(--coc-parchment-dark)]">
      War Ended
    </div>
  );
}

function ForecastLoading() {
  return (
    <div className="mx-auto flex w-full max-w-[800px] flex-col gap-5 px-6 py-6">
      <PanelSkeleton className="h-20" lines={2} />
      <PanelSkeleton className="h-[26rem]" lines={5} />
      <div className="grid gap-4 md:grid-cols-2">
        <PanelSkeleton className="h-56" lines={4} />
        <PanelSkeleton className="h-56" lines={4} />
      </div>
      <PanelSkeleton className="h-72" lines={6} />
    </div>
  );
}

export function ForecastClient({ warId }: { warId: string }) {
  const fetchForecastBundle = useCallback(
    async (): Promise<ForecastBundle> => {
      const [forecast, roster] = await Promise.all([
        getWarForecast(warId, "montecarlo-v1"),
        getWarRoster(warId),
      ]);
      return { forecast, roster };
    },
    [warId],
  );

  const resource = usePollingResource(fetchForecastBundle, 30000);
  const [now, setNow] = useState(() => Date.now());
  const [isManualRefreshing, setIsManualRefreshing] = useState(false);
  const [manualRefreshError, setManualRefreshError] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setNow(Date.now());
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  const view = useMemo(() => {
    if (!resource.data) {
      return null;
    }

    const { forecast, roster } = resource.data;
    const state = roster.state || forecast.state || "preparation";
    const memberMap = new Map<string, WarRosterMember>();

    for (const member of roster.home.members) {
      memberMap.set(normalizeTag(member.player_tag), member);
    }
    for (const member of roster.opponent.members) {
      memberMap.set(normalizeTag(member.player_tag), member);
    }

    const swingRows = (forecast.swing_attacks || []).slice(0, 5).map((attack) => {
      const attacker = memberMap.get(normalizeTag(attack.attacker_tag));
      const defender = memberMap.get(normalizeTag(attack.defender_tag));
      const attackerSide = roster.home.members.some((member) => normalizeTag(member.player_tag) === normalizeTag(attack.attacker_tag)) ? "home" : "opponent";
      const targetSide = attackerSide === "home" ? "opponent" : "home";
      return {
        ...attack,
        attackerName: attacker?.name || attack.attacker_tag,
        attackerTownHall: attacker?.town_hall_level || 0,
        targetPosition: defender?.map_position || 0,
        targetTownHall: defender?.town_hall_level || 0,
        targetSide,
      };
    });

    const timeline = [...(forecast.completed_attacks || roster.completed_attacks || [])]
      .sort((left, right) => {
        const leftOrder = left.attack_order ?? 0;
        const rightOrder = right.attack_order ?? 0;
        return rightOrder - leftOrder;
      })
      .map((attack) => {
        const attacker = memberMap.get(normalizeTag(attack.attacker_tag));
        const defender = memberMap.get(normalizeTag(attack.defender_tag));
        const createdAt = parseDate(attack.created_at);
        const elapsedLabel = createdAt ? formatRelativeSeconds(Math.max(0, Math.floor((now - createdAt.getTime()) / 1000))) : `Hit #${attack.attack_order ?? "?"}`;
        return {
          ...attack,
          attackerName: attacker?.name || attack.attacker_tag,
          targetPosition: defender?.map_position || 0,
          elapsedLabel,
        };
      });

    return {
      forecast,
      roster,
      state,
      swingRows,
      timeline,
    };
  }, [now, resource.data]);

  const secondsSinceUpdate = resource.lastUpdated ? Math.max(0, Math.floor((now - resource.lastUpdated.getTime()) / 1000)) : null;

  async function handleRefreshForecast() {
    if (!resource.data) {
      return;
    }

    setIsManualRefreshing(true);
    setManualRefreshError(null);
    try {
      await ingestWar(resource.data.roster.home.tag);
      await resource.retry();
    } catch (error) {
      setManualRefreshError(error instanceof Error ? error.message : "Unable to refresh forecast right now.");
    } finally {
      setIsManualRefreshing(false);
    }
  }

  if (resource.isLoading && !resource.data) {
    return <ForecastLoading />;
  }

  if (resource.error && !resource.data) {
    return (
      <div className="mx-auto w-full max-w-[800px] px-6 py-6">
        <ErrorPanel message={resource.error.message} onRetry={resource.retry} title="Forecast unavailable" />
      </div>
    );
  }

  const data = view!;
  const winProbPercent = Math.max(0, Math.min(100, data.forecast.win_prob_home * 100));
  const gaugeStroke = gaugeColor(winProbPercent);
  const gaugeEndAngle = (winProbPercent / 100) * 180;

  return (
    <div className="mx-auto flex w-full max-w-[800px] flex-col gap-5 px-6 py-6">
      {resource.error ? <ErrorPanel title="Live sync error" message={resource.error.message} onRetry={resource.retry} /> : null}
      {manualRefreshError ? <ErrorPanel title="Refresh failed" message={manualRefreshError} onRetry={() => setManualRefreshError(null)} /> : null}

      <div className="coc-card flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center justify-center gap-3 sm:justify-start">
          <span className="coc-title text-[1.9rem]">{data.roster.home.name}</span>
          <span className="coc-title text-2xl text-[var(--coc-gold)]">VS</span>
          <span className="coc-title text-[1.9rem]">{data.roster.opponent.name}</span>
        </div>
        <StateBadge state={data.state} />
      </div>

      <div className="coc-card">
        <div className="flex flex-col gap-6">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 className="coc-title text-[28px]">Win probability</h2>
              <p className="mt-2 text-sm text-[var(--coc-parchment-dark)]">
                Live forecast from the latest war state and projected remaining attacks.
              </p>
            </div>
          </div>

          <div className="flex justify-center">
            <svg viewBox="0 0 320 220" className="w-full max-w-[280px]">
              <path
                d={describeArc(160, 180, 110, 180)}
                fill="none"
                stroke="var(--coc-stone)"
                strokeWidth="18"
                strokeLinecap="round"
                opacity="0.3"
              />
              <path
                d={describeArc(160, 180, 110, gaugeEndAngle)}
                fill="none"
                stroke={gaugeStroke}
                strokeWidth="18"
                strokeLinecap="round"
              />
              <text
                x="160"
                y="114"
                textAnchor="middle"
                fill="var(--coc-gold)"
                style={{ fontFamily: "var(--font-coc-title)", fontSize: "36px" }}
              >
                {Math.round(winProbPercent)}%
              </text>
              <text
                x="160"
                y="138"
                textAnchor="middle"
                fill="var(--coc-parchment-dark)"
                style={{ fontFamily: "var(--font-coc-body)", fontSize: "13px" }}
              >
                chance of winning
              </text>
            </svg>
          </div>

          <div className="grid gap-4 sm:grid-cols-[1fr_auto_1fr] sm:items-center">
            <div className="text-center">
              <div className="coc-title text-[32px]">{data.forecast.exp_home_stars.toFixed(1)}</div>
              <div className="mt-1 text-sm uppercase tracking-[0.18em] text-[var(--coc-parchment-dark)]">Expected stars</div>
              <div className="mt-2 text-sm text-[var(--coc-stone-light)]">{data.roster.home.name}</div>
            </div>
            <div className="mx-auto hidden h-14 w-px bg-[rgba(245,200,66,0.4)] sm:block" />
            <div className="text-center">
              <div className="coc-title text-[32px]">{data.forecast.exp_opp_stars.toFixed(1)}</div>
              <div className="mt-1 text-sm uppercase tracking-[0.18em] text-[var(--coc-parchment-dark)]">Expected stars</div>
              <div className="mt-2 text-sm text-[var(--coc-stone-light)]">{data.roster.opponent.name}</div>
            </div>
          </div>

          <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
            <button
              className="coc-btn inline-flex w-fit items-center justify-center gap-2 self-start !px-4 !py-1.5 !text-[13px]"
              disabled={isManualRefreshing}
              onClick={() => void handleRefreshForecast()}
              type="button"
            >
              {isManualRefreshing ? <span className="coc-spinner" /> : null}
              {isManualRefreshing ? "Refreshing..." : "Refresh forecast"}
            </button>
            <div className="flex flex-col items-start gap-2 text-xs sm:items-end">
              {data.forecast.model_version === "heuristic-v1" ? (
                <span
                  className="inline-flex items-center rounded-full border px-3 py-1"
                  style={{
                    background: "rgba(0,0,0,0.32)",
                    borderColor: "rgba(255,255,255,0.12)",
                    color: "var(--coc-stone-light)",
                  }}
                >
                  Heuristic model - improves with more war data
                </span>
              ) : null}
              <span className="text-[var(--coc-stone-light)]">
                {secondsSinceUpdate !== null ? `Last updated ${secondsSinceUpdate} seconds ago` : "Waiting for first sync"}
              </span>
            </div>
          </div>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <div
          className="coc-card"
          style={{
            borderColor: "rgba(39,174,96,0.55)",
            boxShadow:
              "0 0 0 1px rgba(39,174,96,0.35), inset 0 1px 0 rgba(255,230,128,0.12), 0 8px 24px rgba(0,0,0,0.55)",
          }}
        >
          <div className="flex items-start justify-between gap-4">
            <div>
              <h3 className="coc-title text-[24px]">{data.roster.home.name}</h3>
              <p className="mt-2 text-sm text-[var(--coc-parchment-dark)]">Projected finish</p>
            </div>
            <div className="coc-th-badge">Home</div>
          </div>
          <div className="mt-6 flex items-center gap-4">
            <div className="coc-title text-[38px] leading-none">{data.forecast.exp_home_stars.toFixed(1)}★</div>
            <Stars count={3} size={22} />
          </div>
          <div className="mt-5">
            <div className="mb-2 flex items-center justify-between text-sm text-[var(--coc-parchment-dark)]">
              <span>Destruction</span>
              <span>{data.forecast.exp_home_destruction.toFixed(1)}%</span>
            </div>
            <div className="coc-bar-track">
              <div
                className="coc-bar-fill"
                style={{
                  width: `${Math.max(0, Math.min(100, data.forecast.exp_home_destruction))}%`,
                  background: "linear-gradient(90deg, var(--coc-green-dark), var(--coc-green))",
                }}
              />
            </div>
          </div>
        </div>

        <div
          className="coc-card"
          style={{
            borderColor: "rgba(192,57,43,0.6)",
            boxShadow:
              "0 0 0 1px rgba(192,57,43,0.3), inset 0 1px 0 rgba(255,230,128,0.12), 0 8px 24px rgba(0,0,0,0.55)",
          }}
        >
          <div className="flex items-start justify-between gap-4">
            <div>
              <h3 className="coc-title text-[24px]">{data.roster.opponent.name}</h3>
              <p className="mt-2 text-sm text-[var(--coc-parchment-dark)]">Projected finish</p>
            </div>
            <div className="coc-th-badge">Opp</div>
          </div>
          <div className="mt-6 flex items-center gap-4">
            <div className="coc-title text-[38px] leading-none">{data.forecast.exp_opp_stars.toFixed(1)}★</div>
            <Stars count={3} size={22} />
          </div>
          <div className="mt-5">
            <div className="mb-2 flex items-center justify-between text-sm text-[var(--coc-parchment-dark)]">
              <span>Destruction</span>
              <span>{data.forecast.exp_opp_destruction.toFixed(1)}%</span>
            </div>
            <div className="coc-bar-track">
              <div
                className="coc-bar-fill"
                style={{
                  width: `${Math.max(0, Math.min(100, data.forecast.exp_opp_destruction))}%`,
                  background: "linear-gradient(90deg, var(--coc-red-dark), var(--coc-red))",
                }}
              />
            </div>
          </div>
        </div>
      </div>

      {data.state === "inWar" && data.swingRows.length > 0 ? (
        <div className="coc-card">
          <h2 className="coc-title text-[26px]">Key attacks remaining</h2>
          <div className="mt-5 flex flex-col gap-3">
            {data.swingRows.map((row, index) => {
              const impactColor = row.delta_win_prob >= 0 ? "var(--coc-green)" : "var(--coc-red)";
              return (
                <div
                  key={`${row.attacker_tag}-${row.defender_tag}-${index}`}
                  className="flex flex-col gap-3 rounded-xl border border-[rgba(245,200,66,0.14)] bg-black/18 px-4 py-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="flex flex-wrap items-center gap-3">
                    <div className="font-bold text-[var(--coc-parchment)]">{row.attackerName}</div>
                    <span className="coc-th-badge">TH{row.attackerTownHall}</span>
                    <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
                      <path d="M2 8h10M8.5 4.5 12 8l-3.5 3.5" fill="none" stroke="var(--coc-gold)" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                    <div className="font-semibold text-[var(--coc-parchment-dark)]">Base #{row.targetPosition}</div>
                    <span className="coc-th-badge">TH{row.targetTownHall}</span>
                  </div>
                  <span
                    className="inline-flex w-fit items-center rounded-full px-3 py-1 text-sm font-bold"
                    style={{
                      color: impactColor,
                      border: `1px solid ${impactColor}`,
                      background: row.delta_win_prob >= 0 ? "rgba(39,174,96,0.2)" : "rgba(192,57,43,0.2)",
                    }}
                  >
                    {row.delta_win_prob >= 0 ? "+" : ""}
                    {(row.delta_win_prob * 100).toFixed(0)}%
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      ) : null}

      <div className="coc-card">
        <div className="flex items-center justify-between gap-4">
          <h2 className="coc-title text-[26px]">Attack log</h2>
          <div className="text-sm text-[var(--coc-stone-light)]">{data.timeline.length} completed attacks</div>
        </div>

        <div className="mt-5 max-h-[420px] overflow-y-auto rounded-xl border border-[rgba(245,200,66,0.14)] bg-black/12">
          {data.timeline.length > 0 ? (
            data.timeline.map((attack, index) => {
              const defender = attack.clan_side === "home"
                ? data.roster.opponent.members.find((member) => normalizeTag(member.player_tag) === normalizeTag(attack.defender_tag))
                : data.roster.home.members.find((member) => normalizeTag(member.player_tag) === normalizeTag(attack.defender_tag));
              const leftBorder = attack.stars >= 3 ? "3px solid var(--coc-gold)" : "3px solid transparent";

              return (
                <div
                  key={`${attack.attacker_tag}-${attack.defender_tag}-${attack.attack_order ?? index}`}
                  className="grid gap-3 px-4 py-4 sm:grid-cols-[auto_1fr_auto_auto]"
                  style={{
                    background: index % 2 === 0 ? "rgba(255,255,255,0.03)" : "transparent",
                    borderLeft: leftBorder,
                  }}
                >
                  <Stars count={attack.stars} />
                  <div className="min-w-0">
                    <div className="truncate font-semibold text-[var(--coc-parchment)]">
                      {attack.attackerName} → Base #{defender?.map_position || attack.targetPosition || "?"}
                    </div>
                    <div className="mt-1 text-xs text-[var(--coc-stone-light)]">
                      {attack.attack_order ? `Attack #${attack.attack_order}` : "Recorded hit"}
                    </div>
                  </div>
                  <div className="text-sm font-bold text-[var(--coc-parchment-dark)]">{attack.destruction.toFixed(0)}%</div>
                  <div className="text-xs text-[var(--coc-stone-light)]">{attack.elapsedLabel}</div>
                </div>
              );
            })
          ) : (
            <div className="px-4 py-8 text-center text-sm text-[var(--coc-stone-light)]">No completed attacks yet.</div>
          )}
        </div>
      </div>

      <div className="flex flex-wrap gap-3">
        <Link href={`/war/${encodeURIComponent(warId)}/roster`} className="coc-btn inline-flex items-center justify-center">
          Roster
        </Link>
        <Link href={`/war/${encodeURIComponent(warId)}/impact`} className="coc-btn inline-flex items-center justify-center">
          Matchups
        </Link>
        {data.state === "warEnded" ? (
          <Link href={`/war/${encodeURIComponent(warId)}/report`} className="coc-btn coc-btn-red inline-flex items-center justify-center">
            Report
          </Link>
        ) : null}
      </div>
    </div>
  );
}
