"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { ErrorPanel } from "@/components/ErrorPanel";
import {
  ApiError,
  getClanWars,
  ingestClan,
  ingestWar,
  searchClans,
  type ClanSearchItem,
  type ClanWarListItem,
} from "@/lib/api";
import {
  addTrackedClan,
  getTrackedClans,
  removeTrackedClan,
  updateTrackedClan,
  type TrackedClan,
} from "@/lib/trackedClans";

const TAG_PATTERN = /^[0289PYLQGRJCUV]{3,}$/i;

function CrossedSwordsIcon({ size = 24, color = "var(--coc-gold)" }: { size?: number; color?: string }) {
  return (
    <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24">
      <rect x="5" y="10.6" width="14" height="2.2" rx="1.1" fill={color} transform="rotate(45 12 12)" />
      <rect x="5" y="10.6" width="14" height="2.2" rx="1.1" fill={color} transform="rotate(-45 12 12)" />
    </svg>
  );
}

function ClanLevelBadge({ level }: { level: number }) {
  return (
    <span
      className="coc-th-badge inline-flex min-w-[64px] items-center justify-center"
      style={{
        background: "linear-gradient(180deg, var(--coc-green) 0%, var(--coc-green-dark) 100%)",
        color: "var(--coc-parchment)",
      }}
    >
      Lv {level}
    </span>
  );
}

function LeagueBadge({ league }: { league: string }) {
  const normalized = (league || "Unranked").toUpperCase();
  const palette = normalized.includes("LEGEND")
    ? { fill: "#7E57C2", accent: "#D9C7FF" }
    : normalized.includes("CHAMPION")
      ? { fill: "#C0392B", accent: "#FFD2CC" }
      : normalized.includes("MASTER")
        ? { fill: "#8E44AD", accent: "#F0D3FF" }
        : normalized.includes("CRYSTAL")
          ? { fill: "#2980B9", accent: "#D1F0FF" }
          : normalized.includes("GOLD")
            ? { fill: "#C8960C", accent: "#FFF0B5" }
            : normalized.includes("SILVER")
              ? { fill: "#95A5A6", accent: "#F2F5F5" }
              : normalized.includes("BRONZE")
                ? { fill: "#8D5524", accent: "#F1D1B0" }
                : { fill: "var(--coc-shield-blue)", accent: "var(--coc-parchment)" };

  const numeral =
    normalized.match(/\b(III|II|I)\b/)?.[1] ??
    (normalized.includes("LEGEND")
      ? "L"
      : normalized.includes("CHAMPION")
        ? "C"
        : normalized.includes("MASTER")
          ? "M"
          : normalized.includes("CRYSTAL")
            ? "C"
            : normalized.includes("GOLD")
              ? "G"
              : normalized.includes("SILVER")
                ? "S"
                : normalized.includes("BRONZE")
                  ? "B"
                  : "U");

  return (
    <div className="flex min-w-[78px] flex-col items-end gap-1 text-right" title={league}>
      <svg aria-hidden="true" width="28" height="32" viewBox="0 0 32 36">
        <path
          d="M16 1.5C11.6 1.5 7.7 2.7 4.5 4.4v12.2c0 8 4.7 14 11.5 17.9 6.8-3.9 11.5-9.9 11.5-17.9V4.4C24.3 2.7 20.4 1.5 16 1.5Z"
          fill={palette.fill}
          stroke="var(--coc-gold)"
          strokeWidth="2"
          strokeLinejoin="round"
        />
        <text
          x="16"
          y="22"
          textAnchor="middle"
          fill={palette.accent}
          fontFamily="var(--font-coc-title)"
          fontSize="11"
        >
          {numeral}
        </text>
      </svg>
      <span
        className="max-w-[88px] text-[10px] font-bold uppercase tracking-[0.14em]"
        style={{ color: "var(--coc-gold-dark)" }}
      >
        {league}
      </span>
    </div>
  );
}

function looksLikeClanTag(value: string) {
  const normalized = value.trim().toUpperCase();
  if (!normalized) {
    return false;
  }
  if (normalized.startsWith("#")) {
    return TAG_PATTERN.test(normalized.slice(1));
  }
  return TAG_PATTERN.test(normalized);
}

function renderPrivateWarning(label = "Some clans may be private") {
  return <span className="coc-btn coc-btn-chip text-center">{label}</span>;
}

function latestWarUpdates(wars: ClanWarListItem[], fallbackWarId: string | null): Partial<TrackedClan> {
  const latestWar = wars[0];
  if (!latestWar) {
    return {
      lastWarId: fallbackWarId,
      lastWarResult: null,
      lastWarStars: null,
    };
  }

  const stars = `${latestWar.home_stars}-${latestWar.opp_stars}`;
  const outcome =
    latestWar.home_stars > latestWar.opp_stars ? "win" : latestWar.home_stars < latestWar.opp_stars ? "loss" : "draw";

  return {
    lastWarId: latestWar.war_id,
    lastWarResult: latestWar.state === "warEnded" ? outcome : null,
    lastWarStars: stars,
  };
}

function trackedClanStatus(clan: TrackedClan) {
  if (clan.lastWarResult && clan.lastWarStars) {
    if (clan.lastWarResult === "win") {
      return {
        text: `Won ${clan.lastWarStars}`,
        color: "var(--coc-green)",
      };
    }
    if (clan.lastWarResult === "loss") {
      return {
        text: `Lost ${clan.lastWarStars}`,
        color: "var(--coc-red)",
      };
    }
    return {
      text: `Draw ${clan.lastWarStars}`,
      color: "var(--coc-gold)",
    };
  }

  if (clan.lastWarId && clan.lastWarStars) {
    return {
      text: `Tracked war ${clan.lastWarStars}`,
      color: "var(--coc-gold)",
    };
  }

  return {
    text: "Waiting for next war...",
    color: "var(--coc-stone-light)",
  };
}

export default function HomePage() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [results, setResults] = useState<ClanSearchItem[]>([]);
  const [trackedClans, setTrackedClans] = useState<TrackedClan[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [searchWarning, setSearchWarning] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionNotice, setActionNotice] = useState<string | null>(null);
  const [activeTag, setActiveTag] = useState<string | null>(null);
  const [checkingWarTag, setCheckingWarTag] = useState<string | null>(null);
  const [rowWarning, setRowWarning] = useState<{ tag: string; message: string } | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(query.trim());
    }, 400);
    return () => window.clearTimeout(timer);
  }, [query]);

  useEffect(() => {
    setTrackedClans(getTrackedClans());
  }, []);

  useEffect(() => {
    const normalized = debouncedQuery.trim();
    if (normalized.length < 2) {
      setResults([]);
      setSearchError(null);
      setSearchWarning(null);
      setIsSearching(false);
      return;
    }

    let cancelled = false;
    setIsSearching(true);
    setSearchError(null);
    setSearchWarning(null);

    void searchClans(normalized, 12)
      .then((payload) => {
        if (!cancelled) {
          setResults(payload.items);
          setSearchWarning(payload.warning ?? null);
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setResults([]);
          setSearchError(error instanceof Error ? error.message : "Search failed");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsSearching(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [debouncedQuery]);

  const showResults = useMemo(() => debouncedQuery.trim().length >= 2, [debouncedQuery]);

  function syncTrackedClans() {
    setTrackedClans(getTrackedClans());
  }

  async function enrichStoredClan(tag: string, warId: string | null) {
    try {
      const wars = await getClanWars(tag);
      updateTrackedClan(tag, latestWarUpdates(wars.items, warId));
      syncTrackedClans();
    } catch {
      if (warId) {
        updateTrackedClan(tag, { lastWarId: warId });
        syncTrackedClans();
      }
    }
  }

  async function handleTrack(clan: ClanSearchItem) {
    setActiveTag(clan.tag);
    setActionError(null);
    setActionNotice(null);
    setRowWarning(null);

    try {
      let clanIngestRestricted = false;
      try {
        await ingestClan(clan.tag);
      } catch (error: unknown) {
        if (error instanceof ApiError && error.status === 403) {
          clanIngestRestricted = true;
        } else {
          throw error;
        }
      }

      let warId: string | null = null;
      let warLookupRestricted = false;
      try {
        const war = await ingestWar(clan.tag);
        warId = war.war_id ?? null;
      } catch (error: unknown) {
        if (error instanceof ApiError && error.status === 403) {
          warLookupRestricted = true;
        } else {
          throw error;
        }
      }

      addTrackedClan({
        tag: clan.tag,
        name: clan.name,
        level: clan.clan_level,
        memberCount: clan.member_count,
        league: clan.war_league,
        addedAt: new Date().toISOString(),
        lastWarId: warId,
        lastWarResult: null,
        lastWarStars: null,
      });

      syncTrackedClans();
      if (!clanIngestRestricted) {
        await enrichStoredClan(clan.tag, warId);
      }

      setQuery("");
      setDebouncedQuery("");
      setResults([]);
      setSearchWarning(null);

      if (clanIngestRestricted || warLookupRestricted) {
        setActionNotice(`${clan.name} tracked! Some live details are private right now.`);
        setRowWarning({ tag: clan.tag, message: "This clan's details are private" });
      } else if (warId) {
        router.push(`/war/${encodeURIComponent(warId)}/forecast`);
      } else {
        setActionNotice(`${clan.name} tracked! No active war right now.`);
      }
    } catch (error: unknown) {
      if (error instanceof ApiError && error.status === 403) {
        addTrackedClan({
          tag: clan.tag,
          name: clan.name,
          level: clan.clan_level,
          memberCount: clan.member_count,
          league: clan.war_league,
          addedAt: new Date().toISOString(),
          lastWarId: null,
          lastWarResult: null,
          lastWarStars: null,
        });
        syncTrackedClans();
        setActionNotice(`${clan.name} tracked! Some live details are private right now.`);
        setRowWarning({ tag: clan.tag, message: "This clan's details are private" });
      } else {
        setActionError(error instanceof Error ? error.message : "Unable to track this clan right now.");
      }
    } finally {
      setActiveTag(null);
    }
  }

  async function handleCheckForWar(clan: TrackedClan) {
    setCheckingWarTag(clan.tag);
    setActionError(null);
    setActionNotice(null);

    try {
      const war = await ingestWar(clan.tag);
      await enrichStoredClan(clan.tag, war.war_id ?? clan.lastWarId);

      if (war.war_id) {
        router.push(`/war/${encodeURIComponent(war.war_id)}/forecast`);
      } else {
        setActionNotice("Tracked - no active war yet");
      }
    } catch (error: unknown) {
      setActionError(error instanceof Error ? error.message : "Unable to check for a war right now.");
    } finally {
      setCheckingWarTag(null);
    }
  }

  function handleRemove(tag: string) {
    removeTrackedClan(tag);
    syncTrackedClans();
  }

  return (
    <section className="mx-auto flex w-full max-w-[680px] flex-col gap-8 py-6 sm:py-10">
      <div className="text-center">
        <h1 className="coc-title text-5xl">ClashIQ</h1>
        <p className="mt-3 text-base text-[var(--coc-parchment)] opacity-70 sm:text-lg">War prediction powered by data</p>
        <div className="mt-6 flex items-center gap-4">
          <div className="h-px flex-1 bg-[rgba(245,200,66,0.28)]" />
          <CrossedSwordsIcon size={24} color="var(--coc-gold)" />
          <div className="h-px flex-1 bg-[rgba(245,200,66,0.28)]" />
        </div>
      </div>

      <div className="coc-card p-6 sm:p-7">
        <h2 className="coc-title text-[22px]">Find your clan</h2>
        <div className="mt-5">
          <input
            className="coc-input"
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search by clan name or paste tag (#ABC123)"
            value={query}
          />
        </div>

        {showResults ? (
          <div className="mt-4 overflow-hidden rounded-xl border border-[rgba(245,200,66,0.18)] bg-black/15">
            {isSearching ? (
              <div className="flex items-center justify-center gap-3 px-4 py-5 text-sm text-[var(--coc-parchment-dark)]">
                <span className="coc-spinner" />
                Searching clans...
              </div>
            ) : results.length > 0 ? (
              <div className="divide-y divide-[rgba(245,200,66,0.12)]">
                {results.map((clan) => {
                  const isLoading = activeTag === clan.tag;
                  return (
                    <button
                      key={clan.tag}
                      className="flex w-full items-start gap-4 px-4 py-4 text-left transition hover:bg-black/20 disabled:cursor-wait"
                      disabled={Boolean(activeTag)}
                      onClick={() => void handleTrack(clan)}
                      type="button"
                    >
                      <ClanLevelBadge level={clan.clan_level} />
                      <div className="min-w-0 flex-1">
                        <div className="truncate text-base font-bold text-[var(--coc-parchment)]">{clan.name}</div>
                        <div className="mt-1 text-sm text-[var(--coc-stone-light)]">{clan.member_count} members</div>
                        {rowWarning?.tag === clan.tag ? (
                          <div className="mt-3 text-[12px] text-[var(--coc-stone-light)]">{rowWarning.message}</div>
                        ) : null}
                      </div>
                      <div className="flex items-center gap-3">
                        <LeagueBadge league={clan.war_league} />
                        {isLoading ? <span className="coc-spinner" /> : null}
                      </div>
                    </button>
                  );
                })}
              </div>
            ) : searchWarning ? (
              <div className="px-4 py-5 text-sm text-[var(--coc-stone-light)]">
                Search results are limited for this query.
              </div>
            ) : (
              <div className="px-4 py-5 text-sm text-[var(--coc-stone-light)]">
                {looksLikeClanTag(debouncedQuery)
                  ? "No clan found with that tag. Check it's correct and try again."
                  : "No clans found for that search."}
              </div>
            )}
          </div>
        ) : null}
      </div>

      {actionNotice ? (
        <div
          className="coc-card"
          style={{
            borderLeft: "4px solid var(--coc-gold)",
            color: "var(--coc-gold)",
          }}
        >
          <p className="text-sm font-semibold sm:text-base">{actionNotice}</p>
        </div>
      ) : null}

      {trackedClans.length > 0 ? (
        <div>
          <h2 className="coc-title text-[26px]">Your clans</h2>
          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
            {trackedClans.map((clan) => {
              const status = trackedClanStatus(clan);

              return (
                <div key={clan.tag} className="coc-card flex h-full flex-col justify-between gap-4">
                  <div>
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h3 className="coc-title text-[20px]">{clan.name}</h3>
                        <p className="mt-1 text-sm text-[var(--coc-stone-light)]">{clan.memberCount} members</p>
                      </div>
                      <div className="flex items-start gap-2">
                        <LeagueBadge league={clan.league} />
                        <ClanLevelBadge level={clan.level} />
                        <button
                          aria-label={`Remove ${clan.name}`}
                          className="text-lg leading-none text-[var(--coc-stone-light)] transition hover:text-[var(--coc-parchment)]"
                          onClick={() => handleRemove(clan.tag)}
                          type="button"
                        >
                          ×
                        </button>
                      </div>
                    </div>

                    <p className="mt-5 text-sm font-bold" style={{ color: status.color }}>
                      {status.text}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-3">
                    {clan.lastWarId ? (
                      <Link
                        className="coc-btn inline-flex w-fit items-center justify-center !px-4 !py-2 !text-sm"
                        href={`/war/${encodeURIComponent(clan.lastWarId)}/forecast`}
                      >
                        View war
                      </Link>
                    ) : null}
                    <button
                      className="coc-btn inline-flex w-fit items-center justify-center !px-4 !py-2 !text-sm"
                      disabled={checkingWarTag === clan.tag}
                      onClick={() => void handleCheckForWar(clan)}
                      type="button"
                    >
                      {checkingWarTag === clan.tag ? "Checking..." : "Check for war"}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="coc-card flex flex-col items-center justify-center gap-4 py-10 text-center">
          <CrossedSwordsIcon size={48} color="var(--coc-stone-light)" />
          <p className="max-w-sm text-base text-[var(--coc-stone-light)]">No clans tracked yet. Search above to get started.</p>
        </div>
      )}

      {actionError ? (
        <ErrorPanel message={actionError} onRetry={() => setActionError(null)} title="Tracking issue" />
      ) : null}
      {searchError ? (
        <ErrorPanel message={searchError} onRetry={() => setSearchError(null)} title="Search issue" />
      ) : null}
    </section>
  );
}
