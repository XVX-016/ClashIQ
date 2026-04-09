from __future__ import annotations

from typing import Any


def build_matchup_features(attacker_features: dict[str, Any], defender_features: dict[str, Any]) -> dict[str, float | str]:
    th_delta = float(attacker_features.get("town_hall_level", 0.0)) - float(defender_features.get("town_hall_level", 0.0))
    hero_delta = float(attacker_features.get("hero_score", 0.0)) - float(defender_features.get("hero_score", 0.0))
    troop_delta = float(attacker_features.get("troop_score", 0.0)) - float(defender_features.get("troop_score", 0.0))
    spell_delta = float(attacker_features.get("spell_score", 0.0)) - float(defender_features.get("spell_score", 0.0))
    offense_vs_defense = float(attacker_features.get("composite_offense", 0.0)) - float(defender_features.get("composite_defense", 0.0))
    position_delta = float(attacker_features.get("map_position", 0.0)) - float(defender_features.get("map_position", 0.0))

    if th_delta > 0:
        matchup_type = "uphit"
    elif th_delta < 0:
        matchup_type = "downhit"
    else:
        matchup_type = "mirror"

    return {
        "th_delta": round(th_delta, 6),
        "hero_delta": round(hero_delta, 6),
        "troop_delta": round(troop_delta, 6),
        "spell_delta": round(spell_delta, 6),
        "offense_vs_defense": round(offense_vs_defense, 6),
        "matchup_type": matchup_type,
        "position_delta": round(position_delta, 6),
    }
