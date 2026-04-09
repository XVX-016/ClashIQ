from __future__ import annotations

from math import sqrt
from typing import Any


def _mean(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def _std(values: list[float]) -> float:
    if len(values) <= 1:
        return 0.0
    avg = _mean(values)
    variance = sum((value - avg) ** 2 for value in values) / len(values)
    return sqrt(variance)


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def build_clan_features(player_feature_dicts: list[dict[str, Any]]) -> dict[str, float]:
    if not player_feature_dicts:
        return {
            "avg_th": 0.0,
            "std_th": 0.0,
            "min_th": 0.0,
            "max_th": 0.0,
            "avg_hero_score": 0.0,
            "avg_troop_score": 0.0,
            "avg_offense_score": 0.0,
            "avg_war_stars_proxy": 0.0,
            "top5_offense_mean": 0.0,
            "bottom5_liability": 0.0,
            "roster_offense_variance": 0.0,
            "clan_strength": 0.0,
        }

    th_values = [float(player.get("town_hall_level", 0.0)) for player in player_feature_dicts]
    hero_scores = [float(player.get("hero_score", 0.0)) for player in player_feature_dicts]
    troop_scores = [float(player.get("troop_score", 0.0)) for player in player_feature_dicts]
    offense_scores = [float(player.get("composite_offense", 0.0)) for player in player_feature_dicts]
    war_stars_proxy = [float(player.get("war_stars_proxy", 0.0)) for player in player_feature_dicts]

    ranked_offense = sorted(offense_scores, reverse=True)
    avg_th = _mean(th_values)
    avg_th_norm = _clamp((avg_th - 1.0) / 15.0, 0.0, 1.0)
    avg_hero_score = _mean(hero_scores)
    avg_troop_score = _mean(troop_scores)
    avg_offense_score = _mean(offense_scores)
    top5_offense_mean = _mean(ranked_offense[:5])
    bottom5_liability = _mean(sorted(offense_scores)[:5])
    avg_war_stars_proxy = _mean(war_stars_proxy)
    clan_strength = (
        (0.40 * avg_th_norm)
        + (0.25 * avg_hero_score)
        + (0.20 * top5_offense_mean)
        + (0.15 * avg_war_stars_proxy)
    )

    return {
        "avg_th": round(avg_th, 6),
        "std_th": round(_std(th_values), 6),
        "min_th": round(min(th_values), 6),
        "max_th": round(max(th_values), 6),
        "avg_hero_score": round(avg_hero_score, 6),
        "avg_troop_score": round(avg_troop_score, 6),
        "avg_offense_score": round(avg_offense_score, 6),
        "avg_war_stars_proxy": round(avg_war_stars_proxy, 6),
        "top5_offense_mean": round(top5_offense_mean, 6),
        "bottom5_liability": round(bottom5_liability, 6),
        "roster_offense_variance": round(_std(offense_scores), 6),
        "clan_strength": round(clan_strength, 6),
    }
