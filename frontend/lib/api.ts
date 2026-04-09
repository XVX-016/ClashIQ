export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

const API_BASE_URL = (process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

export type WarAttack = {
  attack_order?: number | null;
  attacker_tag: string;
  defender_tag: string;
  stars: number;
  destruction: number;
  clan_side?: "home" | "opponent" | null;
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
  war_id: string;
  war_type: string;
  changed: boolean;
  attacks_seen: number;
  attacks_inserted: number;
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

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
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
      const body = await response.json();
      detail = typeof body?.detail === "string" ? body.detail : JSON.stringify(body);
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
  return fetchJson<{ status: string; service?: string }>("/health");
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
