from __future__ import annotations

from typing import Any


def _normalize_tag(tag: str | None) -> str:
    return (tag or "").strip().upper()


def _get_value(record: Any, key: str, default: Any = None) -> Any:
    if isinstance(record, dict):
        return record.get(key, default)
    return getattr(record, key, default)


def _side_payloads(current_war: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    if "home" in current_war and "opponent" in current_war:
        return current_war.get("home") or {}, current_war.get("opponent") or {}
    return current_war.get("clan") or {}, current_war.get("opponent") or {}


def _member_offense_value(member: dict[str, Any]) -> float:
    rating_payload = member.get("player_war_rating") if isinstance(member.get("player_war_rating"), dict) else {}
    for key in ("offense_rating", "offense_score", "composite_offense"):
        value = member.get(key)
        if value is None and rating_payload:
            value = rating_payload.get(key)
        if value is not None:
            return float(value)
    return 0.0


def _best_attack_by_defender(attacks: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    best: dict[str, dict[str, float]] = {}
    for attack in attacks:
        defender_tag = _normalize_tag(
            attack.get("defender_tag") or attack.get("defenderTag")
        )
        if not defender_tag:
            continue
        stars = int(attack.get("stars", 0) or 0)
        destruction = float(
            attack.get("destruction", attack.get("destructionPercentage", 0.0)) or 0.0
        )
        existing = best.get(defender_tag)
        if existing is None or stars > existing["stars"] or (
            stars == existing["stars"] and destruction > existing["destruction"]
        ):
            best[defender_tag] = {"stars": stars, "destruction": destruction}
    return best


def build_war_state_features(current_war: dict[str, Any], attacks_so_far: list[dict[str, Any]]) -> dict[str, float | int]:
    home_payload, opp_payload = _side_payloads(current_war)
    home_members = list(home_payload.get("members") or [])
    opp_members = list(opp_payload.get("members") or [])
    attacks_per_member = int(current_war.get("attacksPerMember") or 0)
    if attacks_per_member <= 0:
        attacks_per_member = 2

    home_tags = {_normalize_tag(member.get("tag")) for member in home_members if member.get("tag")}
    opp_tags = {_normalize_tag(member.get("tag")) for member in opp_members if member.get("tag")}

    home_attacks: list[dict[str, Any]] = []
    opp_attacks: list[dict[str, Any]] = []
    attacks_used_by_attacker: dict[str, int] = {}

    for attack in attacks_so_far:
        attacker_tag = _normalize_tag(attack.get("attacker_tag") or attack.get("attackerTag"))
        clan_side = str(attack.get("clan_side") or attack.get("clanSide") or "").lower()
        if attacker_tag:
            attacks_used_by_attacker[attacker_tag] = attacks_used_by_attacker.get(attacker_tag, 0) + 1

        if attacker_tag in home_tags or clan_side == "home":
            home_attacks.append(attack)
        elif attacker_tag in opp_tags or clan_side == "opponent":
            opp_attacks.append(attack)

    home_total_attacks = len(home_members) * attacks_per_member
    opp_total_attacks = len(opp_members) * attacks_per_member
    attacks_remaining_home = max(home_total_attacks - len(home_attacks), 0)
    attacks_remaining_opp = max(opp_total_attacks - len(opp_attacks), 0)

    home_stars = float(home_payload.get("stars", 0) or 0)
    opp_stars = float(opp_payload.get("stars", 0) or 0)
    home_destruction = float(home_payload.get("destructionPercentage", home_payload.get("destruction", 0.0)) or 0.0)
    opp_destruction = float(opp_payload.get("destructionPercentage", opp_payload.get("destruction", 0.0)) or 0.0)

    best_home_hits = _best_attack_by_defender(home_attacks)
    best_opp_hits = _best_attack_by_defender(opp_attacks)
    bases_tripled_home = sum(1 for result in best_home_hits.values() if int(result["stars"]) >= 3)
    bases_tripled_opp = sum(1 for result in best_opp_hits.values() if int(result["stars"]) >= 3)

    ranked_home = sorted(home_members, key=_member_offense_value, reverse=True)[:3]
    top3_hitters_unused_home = sum(
        1
        for member in ranked_home
        if attacks_used_by_attacker.get(_normalize_tag(member.get("tag")), 0) < attacks_per_member
    )

    cleanup_candidates = sum(
        1 for result in best_home_hits.values() if 1 <= int(result["stars"]) <= 2
    )
    expected_cleanup_value = min(cleanup_candidates, attacks_remaining_home)

    return {
        "attacks_remaining_home": attacks_remaining_home,
        "attacks_remaining_opp": attacks_remaining_opp,
        "current_star_gap": round(home_stars - opp_stars, 6),
        "destruction_gap": round(home_destruction - opp_destruction, 6),
        "bases_tripled_home": bases_tripled_home,
        "bases_tripled_opp": bases_tripled_opp,
        "top3_hitters_unused_home": top3_hitters_unused_home,
        "expected_cleanup_value": expected_cleanup_value,
    }

