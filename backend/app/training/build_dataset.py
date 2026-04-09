from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import PlayerSnapshot, War, WarAttack, WarMember
from backend.app.db.session import AsyncSessionFactory
from backend.app.features.player_features import build_player_features
from backend.app.models.attack_model import AttackOutcomeModel

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_PATH = PROJECT_ROOT / "data" / "attack_training.parquet"


def _normalize_tag(tag: str | None) -> str:
    return (tag or "").strip().upper()


async def _load_latest_snapshot(
    player_tag: str,
    war_start_time,
    db_session: AsyncSession,
) -> PlayerSnapshot | None:
    stmt = (
        select(PlayerSnapshot)
        .where(PlayerSnapshot.player_tag == _normalize_tag(player_tag))
        .where(PlayerSnapshot.captured_at <= war_start_time)
        .order_by(PlayerSnapshot.captured_at.desc())
        .limit(1)
    )
    snapshot = (await db_session.execute(stmt)).scalar_one_or_none()
    if snapshot is not None:
        return snapshot
    fallback_stmt = (
        select(PlayerSnapshot)
        .where(PlayerSnapshot.player_tag == _normalize_tag(player_tag))
        .order_by(PlayerSnapshot.captured_at.desc())
        .limit(1)
    )
    return (await db_session.execute(fallback_stmt)).scalar_one_or_none()


def _fallback_payload(member: WarMember) -> dict[str, Any]:
    return {
        "player_tag": member.player_tag,
        "town_hall_level": member.town_hall_level or 1,
        "war_stars": 0,
        "attack_wins": 0,
        "heroes_json": [],
        "troops_json": [],
        "spells_json": [],
    }


def _best_damage_before(attacks: list[dict[str, Any]], defender_tag: str) -> float:
    best = 0.0
    normalized_defender = _normalize_tag(defender_tag)
    for attack in attacks:
        if _normalize_tag(attack.get("defender_tag")) != normalized_defender:
            continue
        best = max(best, float(attack.get("destruction", 0.0) or 0.0))
    return best


async def build_dataset() -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    async with AsyncSessionFactory() as session:
        wars = (await session.execute(select(War).order_by(War.start_time.asc().nullslast()))).scalars().all()
        for war in wars:
            if war.start_time is None:
                continue

            members = (await session.execute(select(WarMember).where(WarMember.war_id == war.war_id))).scalars().all()
            member_map = {(member.clan_side, _normalize_tag(member.player_tag)): member for member in members}
            attacks = (
                await session.execute(
                    select(WarAttack)
                    .where(WarAttack.war_id == war.war_id)
                    .order_by(WarAttack.attack_order.asc().nullslast(), WarAttack.id.asc())
                )
            ).scalars().all()
            prior_attacks_by_side: dict[str, list[dict[str, Any]]] = {"home": [], "opponent": []}
            snapshot_cache: dict[str, PlayerSnapshot | None] = {}

            home_members = [member for member in members if member.clan_side == "home"]
            opp_members = [member for member in members if member.clan_side == "opponent"]
            home_avg_th = sum((member.town_hall_level or 1) for member in home_members) / max(len(home_members), 1)
            opp_avg_th = sum((member.town_hall_level or 1) for member in opp_members) / max(len(opp_members), 1)
            home_tags = {_normalize_tag(member.player_tag) for member in home_members}
            opp_tags = {_normalize_tag(member.player_tag) for member in opp_members}

            for attack in attacks:
                attacker_tag = _normalize_tag(attack.attacker_tag)
                defender_tag = _normalize_tag(attack.defender_tag)
                attacker_side = "home" if attacker_tag in home_tags else "opponent"
                defender_side = "opponent" if attacker_side == "home" else "home"
                attacker_member = member_map.get((attacker_side, attacker_tag))
                defender_member = member_map.get((defender_side, defender_tag))
                if attacker_member is None or defender_member is None:
                    continue

                if attacker_tag not in snapshot_cache:
                    snapshot_cache[attacker_tag] = await _load_latest_snapshot(attacker_tag, war.start_time, session)
                if defender_tag not in snapshot_cache:
                    snapshot_cache[defender_tag] = await _load_latest_snapshot(defender_tag, war.start_time, session)

                attacker_snapshot = snapshot_cache[attacker_tag]
                defender_snapshot = snapshot_cache[defender_tag]
                attacker_features = build_player_features(attacker_snapshot or _fallback_payload(attacker_member))
                defender_features = build_player_features(defender_snapshot or _fallback_payload(defender_member))
                clan_avg_th = home_avg_th if attacker_side == "home" else opp_avg_th
                th_delta = float(attacker_features["town_hall_level"]) - float(defender_features["town_hall_level"])
                matchup_type = "uphit" if th_delta > 0 else "downhit" if th_delta < 0 else "mirror"
                prior_same_side = prior_attacks_by_side[attacker_side]
                base_damage = _best_damage_before(prior_same_side, defender_tag)

                rows.append(
                    {
                        "war_id": war.war_id,
                        "war_start_time": war.start_time,
                        "th_delta_from_avg": float(attacker_features["town_hall_level"]) - float(clan_avg_th),
                        "hero_score": float(attacker_features["hero_score"]),
                        "troop_score": float(attacker_features["troop_score"]),
                        "spell_score": float(attacker_features["spell_score"]),
                        "composite_offense": float(attacker_features["composite_offense"]),
                        "offense_rating": float(attacker_member.offense_rating if attacker_member.offense_rating is not None else float(attacker_features["composite_offense"]) * 1500.0),
                        "composite_defense": float(defender_features["composite_defense"]),
                        "defense_rating": float(defender_member.defense_rating if defender_member.defense_rating is not None else float(defender_features["composite_defense"]) * 1500.0),
                        "town_hall_level": int(defender_features["town_hall_level"]),
                        "matchup_type": AttackOutcomeModel.encode_matchup_type(matchup_type),
                        "position_delta": int((attacker_member.map_position or 0) - (defender_member.map_position or 0)),
                        "attack_order": int(attack.attack_order or 0),
                        "is_cleanup": int(base_damage > 0.0),
                        "base_already_damaged_pct": float(base_damage),
                        "stars": int(attack.stars),
                        "destruction": float(attack.destruction),
                    }
                )
                prior_same_side.append(
                    {
                        "defender_tag": defender_tag,
                        "destruction": float(attack.destruction),
                        "stars": int(attack.stars),
                    }
                )

    df = pd.DataFrame(rows)
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(DATA_PATH, index=False)
    print(f"dataset_shape={df.shape}")
    if not df.empty:
        print("label_distribution=")
        print(df["stars"].value_counts().sort_index().to_string())
    return df


if __name__ == "__main__":
    asyncio.run(build_dataset())
