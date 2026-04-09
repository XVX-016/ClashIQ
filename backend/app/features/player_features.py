from __future__ import annotations

from math import log1p
from typing import Any

HOME_VILLAGE = "home"

HERO_MAX_LEVELS = {
    "Barbarian King": 100,
    "Archer Queen": 100,
    "Grand Warden": 75,
    "Royal Champion": 50,
    "Minion Prince": 100,
}

TROOP_MAX_LEVELS = {
    "Barbarian": 13,
    "Archer": 13,
    "Giant": 13,
    "Goblin": 10,
    "Wall Breaker": 13,
    "Balloon": 12,
    "Wizard": 12,
    "Healer": 10,
    "Dragon": 12,
    "P.E.K.K.A": 12,
    "Baby Dragon": 11,
    "Miner": 11,
    "Electro Dragon": 8,
    "Yeti": 6,
    "Dragon Rider": 5,
    "Electro Titan": 4,
    "Root Rider": 5,
    "Thrower": 4,
    "Minion": 12,
    "Hog Rider": 14,
    "Valkyrie": 11,
    "Golem": 14,
    "Witch": 8,
    "Lava Hound": 7,
    "Bowler": 8,
    "Ice Golem": 9,
    "Headhunter": 4,
    "Apprentice Warden": 4,
    "Druid": 4,
    "Super Barbarian": 13,
    "Super Archer": 13,
    "Super Giant": 13,
    "Sneaky Goblin": 10,
    "Super Wall Breaker": 13,
    "Rocket Balloon": 12,
    "Super Wizard": 12,
    "Super Dragon": 12,
    "Inferno Dragon": 10,
    "Super Minion": 12,
    "Super Valkyrie": 11,
    "Super Witch": 8,
    "Ice Hound": 7,
    "Super Bowler": 8,
    "Super Miner": 11,
    "Super Hog Rider": 14,
    "Super Wall Breaker": 13,
    "Super Yeti": 6,
}

TROOP_WEIGHTS = {
    "Barbarian": 1.0,
    "Archer": 1.0,
    "Giant": 5.0,
    "Goblin": 1.0,
    "Wall Breaker": 2.0,
    "Balloon": 5.0,
    "Wizard": 4.0,
    "Healer": 14.0,
    "Dragon": 20.0,
    "P.E.K.K.A": 25.0,
    "Baby Dragon": 10.0,
    "Miner": 6.0,
    "Electro Dragon": 30.0,
    "Yeti": 18.0,
    "Dragon Rider": 25.0,
    "Electro Titan": 32.0,
    "Root Rider": 20.0,
    "Thrower": 8.0,
    "Minion": 2.0,
    "Hog Rider": 5.0,
    "Valkyrie": 8.0,
    "Golem": 30.0,
    "Witch": 12.0,
    "Lava Hound": 30.0,
    "Bowler": 6.0,
    "Ice Golem": 15.0,
    "Headhunter": 6.0,
    "Apprentice Warden": 20.0,
    "Druid": 16.0,
}

SPELL_MAX_LEVELS = {
    "Lightning Spell": 12,
    "Healing Spell": 11,
    "Rage Spell": 7,
    "Jump Spell": 5,
    "Freeze Spell": 8,
    "Clone Spell": 8,
    "Invisibility Spell": 5,
    "Recall Spell": 7,
    "Poison Spell": 11,
    "Earthquake Spell": 6,
    "Haste Spell": 6,
    "Skeleton Spell": 8,
    "Bat Spell": 7,
    "Overgrowth Spell": 5,
}

SPELL_WEIGHTS = {
    "Lightning Spell": 1.0,
    "Healing Spell": 2.0,
    "Rage Spell": 2.0,
    "Jump Spell": 2.0,
    "Freeze Spell": 1.0,
    "Clone Spell": 3.0,
    "Invisibility Spell": 1.0,
    "Recall Spell": 2.0,
    "Poison Spell": 1.0,
    "Earthquake Spell": 1.0,
    "Haste Spell": 1.0,
    "Skeleton Spell": 1.0,
    "Bat Spell": 1.0,
    "Overgrowth Spell": 2.0,
}


def _get_value(record: Any, key: str, default: Any = None) -> Any:
    if isinstance(record, dict):
        return record.get(key, default)
    return getattr(record, key, default)


def _normalize_tag(tag: str | None) -> str:
    return (tag or "").strip().upper()


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _to_list(entries: Any) -> list[dict[str, Any]]:
    if not entries:
        return []
    return [entry for entry in entries if isinstance(entry, dict)]


def _resolve_max_level(entry: dict[str, Any], fallback_map: dict[str, int]) -> float:
    level = float(entry.get("level") or 0.0)
    explicit_max = entry.get("maxLevel")
    if explicit_max:
        return float(explicit_max)
    fallback_max = fallback_map.get(str(entry.get("name") or ""))
    if fallback_max:
        return float(fallback_max)
    return max(level, 1.0)


def _should_include_home_village(entry: dict[str, Any]) -> bool:
    village = str(entry.get("village") or "").lower()
    return not village or village == HOME_VILLAGE


def _normalized_average(entries: list[dict[str, Any]], fallback_map: dict[str, int]) -> float:
    normalized_values = []
    for entry in entries:
        if not _should_include_home_village(entry):
            continue
        max_level = _resolve_max_level(entry, fallback_map)
        level = float(entry.get("level") or 0.0)
        normalized_values.append(_clamp(level / max(max_level, 1.0), 0.0, 1.0))
    if not normalized_values:
        return 0.0
    return sum(normalized_values) / len(normalized_values)


def _weighted_normalized_average(
    entries: list[dict[str, Any]],
    fallback_map: dict[str, int],
    weights: dict[str, float],
) -> float:
    weighted_sum = 0.0
    total_weight = 0.0
    for entry in entries:
        if not _should_include_home_village(entry):
            continue
        name = str(entry.get("name") or "")
        weight = float(weights.get(name, 1.0))
        max_level = _resolve_max_level(entry, fallback_map)
        level = float(entry.get("level") or 0.0)
        weighted_sum += _clamp(level / max(max_level, 1.0), 0.0, 1.0) * weight
        total_weight += weight
    if total_weight <= 0.0:
        return 0.0
    return weighted_sum / total_weight


def _attack_wins_bucket_norm(town_hall_level: int) -> float:
    if town_hall_level <= 6:
        return log1p(50)
    if town_hall_level <= 9:
        return log1p(250)
    if town_hall_level <= 11:
        return log1p(750)
    if town_hall_level <= 13:
        return log1p(2000)
    if town_hall_level <= 15:
        return log1p(5000)
    return log1p(8000)


def build_player_features(players_snapshot: Any) -> dict[str, float | int | str]:
    town_hall_level = int(_get_value(players_snapshot, "town_hall_level", _get_value(players_snapshot, "townHallLevel", 1)) or 1)
    war_stars = float(_get_value(players_snapshot, "war_stars", _get_value(players_snapshot, "warStars", 0)) or 0.0)
    attack_wins = float(_get_value(players_snapshot, "attack_wins", _get_value(players_snapshot, "attackWins", 0)) or 0.0)
    heroes = _to_list(_get_value(players_snapshot, "heroes_json", _get_value(players_snapshot, "heroes", [])))
    troops = _to_list(_get_value(players_snapshot, "troops_json", _get_value(players_snapshot, "troops", [])))
    spells = _to_list(_get_value(players_snapshot, "spells_json", _get_value(players_snapshot, "spells", [])))
    th_norm = _clamp((town_hall_level - 1) / 15.0, 0.0, 1.0)

    hero_score = _normalized_average(heroes, HERO_MAX_LEVELS)
    troop_score = _weighted_normalized_average(troops, TROOP_MAX_LEVELS, TROOP_WEIGHTS)
    spell_score = _weighted_normalized_average(spells, SPELL_MAX_LEVELS, SPELL_WEIGHTS)
    war_stars_proxy = min(war_stars / max(attack_wins, 1.0), 3.0)
    attack_wins_proxy = _clamp(log1p(max(attack_wins, 0.0)) / _attack_wins_bucket_norm(town_hall_level), 0.0, 1.0)
    composite_offense = (0.35 * th_norm) + (0.30 * hero_score) + (0.20 * troop_score) + (0.15 * spell_score)
    composite_defense = (0.40 * th_norm) + (0.35 * hero_score) + (0.25 * troop_score)

    return {
        "player_tag": _normalize_tag(_get_value(players_snapshot, "player_tag", _get_value(players_snapshot, "tag", ""))),
        "town_hall_level": town_hall_level,
        "hero_score": round(hero_score, 6),
        "troop_score": round(troop_score, 6),
        "spell_score": round(spell_score, 6),
        "war_stars_proxy": round(war_stars_proxy, 6),
        "attack_wins_proxy": round(attack_wins_proxy, 6),
        "composite_offense": round(composite_offense, 6),
        "composite_defense": round(composite_defense, 6),
    }
