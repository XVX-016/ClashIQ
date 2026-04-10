export interface TrackedClan {
  tag: string;
  name: string;
  level: number;
  memberCount: number;
  league: string;
  addedAt: string;
  lastWarId: string | null;
  lastWarResult: "win" | "loss" | "draw" | null;
  lastWarStars: string | null;
}

const STORAGE_KEY = "clashiq_tracked_clans";

export function getTrackedClans(): TrackedClan[] {
  if (typeof window === "undefined") {
    return [];
  }

  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as TrackedClan[]) : [];
  } catch {
    return [];
  }
}

export function addTrackedClan(clan: TrackedClan): void {
  const existing = getTrackedClans();
  const filtered = existing.filter((currentClan) => currentClan.tag !== clan.tag);
  localStorage.setItem(STORAGE_KEY, JSON.stringify([clan, ...filtered]));
}

export function removeTrackedClan(tag: string): void {
  const existing = getTrackedClans().filter((clan) => clan.tag !== tag);
  localStorage.setItem(STORAGE_KEY, JSON.stringify(existing));
}

export function updateTrackedClan(tag: string, updates: Partial<TrackedClan>): void {
  const existing = getTrackedClans();
  const updated = existing.map((clan) => (clan.tag === tag ? { ...clan, ...updates } : clan));
  localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
}
