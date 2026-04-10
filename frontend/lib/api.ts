export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

const BASE = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000").replace(/\/$/, "");

interface ErrorResponseBody {
  detail?: string;
}

interface HealthResponse {
  status: string;
  version?: string;
  service?: string;
}

export type ClanSearchItem = {
  tag: string;
  name: string;
  clan_level: number;
  member_count: number;
  war_league: string;
};

export type ClanSearchResponse = {
  items: ClanSearchItem[];
  warning?: string | null;
};

export type TrackedClanResponse = {
  clan_tag: string;
  name: string;
  clan_level: number;
  member_count: number;
  war_league: string;
  last_war: {
    war_id: string;
    state: string;
    outcome: "win" | "loss" | "draw";
    result_label: string;
    home_stars: number;
    opp_stars: number;
  } | null;
};

export type ClanInfoResponse = {
  clan_tag: string;
  name: string;
  clan_level: number;
  member_count: number;
  war_league: string;
  description: string;
  last_war: {
    war_id: string;
    state: string;
    outcome: "win" | "loss" | "draw";
    result_label: string;
    home_stars: number;
    opp_stars: number;
  } | null;
};

export type ClanWarListItem = {
  war_id: string;
  state: string;
  start_time: string | null;
  end_time: string | null;
  opponent_tag: string;
  home_stars: number;
  opp_stars: number;
  win_prob_final: number | null;
};

export type ClanWarsResponse = {
  clan_tag: string;
  items: ClanWarListItem[];
};

export type WarAttack = {
  attack_order?: number | null;
  attacker_tag: string;
  defender_tag: string;
  stars: number;
  destruction: number;
  clan_side?: "home" | "opponent" | null;
  created_at?: string | null;
};

export type WarForecastResponse = {
  war_id: string;
  state?: string;
  team_size?: number;
  win_prob_home: number;
  exp_home_stars: number;
  exp_opp_stars: number;
  exp_home_destruction: number;
  exp_opp_destruction: number;
  model_version: string;
  confidence: string;
  attack_model_source?: string;
  star_distribution_home?: number[];
  swing_attacks?: Array<{
    attacker_tag: string;
    defender_tag: string;
    delta_win_prob: number;
  }>;
  completed_attacks?: WarAttack[];
};

export type WarMatchup = {
  side: "home" | "opponent";
  attacker_tag: string;
  defender_tag: string;
  attacks_remaining: number;
  base_already_damaged_pct: number;
  p0: number;
  p1: number;
  p2: number;
  p3: number;
  expected_stars: number;
  exp_destruction: number;
};

export type WarMatchupsResponse = {
  war_id: string;
  model_version: string;
  attack_model_source?: string;
  home_matchups: WarMatchup[];
  opp_matchups: WarMatchup[];
};

export type WarRosterMember = {
  player_tag: string;
  name: string;
  map_position: number;
  town_hall_level: number;
  offense_score: number;
  defense_score: number;
  offense_rating: number;
  defense_rating: number;
  composite_offense: number;
  composite_defense: number;
  attacks_used: number;
  attacks_remaining: number;
  rating_source?: string;
};

export type WarRosterResponse = {
  war_id: string;
  state: string;
  war_type: string;
  team_size: number;
  attacks_per_member: number;
  home: {
    tag: string;
    name: string;
    members: WarRosterMember[];
  };
  opponent: {
    tag: string;
    name: string;
    members: WarRosterMember[];
  };
  completed_attacks: WarAttack[];
};

export type IngestClanResponse = {
  clan_tag: string;
  players_processed: number;
  players_failed: number;
  failures: Array<{ player_tag: string; error: string }>;
};

export type IngestWarResponse = {
  status: "ok" | "notInWar";
  war_id: string | null;
  state?: string;
  message?: string;
};

export type PlayerRatingResponse = {
  player_tag: string;
  offense_rating: number;
  defense_rating: number;
  games_played: number;
  percentile_offense: number;
  percentile_defense: number;
};

export type FinalizeWarResponse = {
  war_id: string;
  rating_update: {
    war_id: string;
    players_updated: number;
    attacks_processed: number;
    avg_abs_star_error: number;
  };
  prediction_accuracy: {
    war_id: string;
    prediction_runs_updated: number;
    actual_outcome: string;
  };
};

export type WarReportResponse = {
  war_id: string;
  state: string;
  war_type: string;
  attacks_per_member: number;
  war_date: string;
  home_name: string;
  opponent_name: string;
  result: {
    outcome: "win" | "loss" | "draw";
    home_stars: number;
    opp_stars: number;
    home_destruction: number;
    opp_destruction: number;
  };
  prediction_accuracy: {
    predicted_outcome: "win" | "loss" | "draw";
    actual_outcome: "win" | "loss" | "draw";
    predicted_win_prob: number;
    prediction_error: number;
    brier_score: number;
    was_correct: boolean;
    model_version: string;
  };
  forecast_timeline: Array<{
    generated_at: string;
    win_prob_home: number;
  }>;
  player_performance: Array<{
    player_tag: string;
    name: string;
    map_position: number;
    town_hall_level: number;
    expected_stars: number;
    actual_stars: number;
    delta: number;
  }>;
  top_overperformers: string[];
  bottom_underperformers: string[];
  attack_model_source?: string;
};

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const body = (await response.json()) as ErrorResponseBody;
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body);
    } catch {
      try {
        detail = await response.text();
      } catch {
        detail = `Request failed with status ${response.status}`;
      }
    }
    throw new ApiError(response.status, detail);
  }

  return (await response.json()) as T;
}

export function getHealth() {
  return fetchJson<HealthResponse>("/health");
}

export async function searchClans(query: string, limit = 8): Promise<ClanSearchResponse> {
  const response = await fetch(`${BASE}/clans/search?q=${encodeURIComponent(query)}&limit=${limit}`, {
    headers: {
      Accept: "application/json",
    },
    cache: "no-store",
  });

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const body = (await response.json()) as ErrorResponseBody;
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body);
    } catch {
      try {
        detail = await response.text();
      } catch {
        detail = `Request failed with status ${response.status}`;
      }
    }
    throw new ApiError(response.status, detail);
  }

  const body = (await response.json()) as { items: ClanSearchItem[] };
  return {
    items: body.items,
    warning: response.headers.get("X-Search-Warning"),
  };
}

export function trackClan(clanTag: string) {
  return fetchJson<TrackedClanResponse>(`/clans/${encodeURIComponent(clanTag)}/track`, { method: "POST" });
}

export function getClanInfo(clanTag: string) {
  return fetchJson<ClanInfoResponse>(`/clans/${encodeURIComponent(clanTag)}/info`);
}

export function getClanWars(clanTag: string) {
  return fetchJson<ClanWarsResponse>(`/clans/${encodeURIComponent(clanTag)}/wars`);
}

export function getWarForecast(warId: string, modelVersion = "montecarlo-v1") {
  return fetchJson<WarForecastResponse>(`/wars/${encodeURIComponent(warId)}/forecast?model_version=${encodeURIComponent(modelVersion)}`);
}

export function getWarMatchups(warId: string, modelVersion = "montecarlo-v1") {
  return fetchJson<WarMatchupsResponse>(`/wars/${encodeURIComponent(warId)}/matchups?model_version=${encodeURIComponent(modelVersion)}`);
}

export function getWarRoster(warId: string) {
  return fetchJson<WarRosterResponse>(`/wars/${encodeURIComponent(warId)}/roster`);
}

export function getWarReport(warId: string) {
  return fetchJson<WarReportResponse>(`/wars/${encodeURIComponent(warId)}/report`);
}

export function ingestClan(clanTag: string) {
  return fetchJson<IngestClanResponse>(`/ingest/clan/${encodeURIComponent(clanTag)}`, { method: "POST" });
}

export function ingestWar(clanTag: string) {
  return fetchJson<IngestWarResponse>(`/ingest/war/${encodeURIComponent(clanTag)}`, { method: "POST" });
}

export function getPlayerRating(playerTag: string) {
  return fetchJson<PlayerRatingResponse>(`/players/${encodeURIComponent(playerTag)}/rating`);
}

export function finalizeWar(warId: string) {
  return fetchJson<FinalizeWarResponse>(`/wars/${encodeURIComponent(warId)}/finalize`, { method: "POST" });
}
