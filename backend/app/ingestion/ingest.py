from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import PlayerSnapshot, War, WarAttack, WarMember
from backend.app.ingestion.coc_client import ClashOfClansClient, CocNotInWarError
from backend.app.settings import get_settings

logger = logging.getLogger(__name__)


def _normalize_tag(tag: str | None) -> str:
    return (tag or "").strip().upper()


def _parse_coc_time(raw_value: str | None) -> datetime | None:
    if not raw_value:
        return None
    normalized = raw_value
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    return datetime.fromisoformat(normalized)


def _extract_town_hall_level(payload: dict[str, Any]) -> int | None:
    return payload.get("townhallLevel") or payload.get("townHallLevel")


def _derive_war_id(
    war_payload: dict[str, Any],
    *,
    requested_clan_tag: str,
    war_type: str,
    source_war_tag: str | None = None,
) -> str:
    if war_type == "regular":
        preparation_start_time = war_payload.get("preparationStartTime")
        if preparation_start_time:
            return f"{_normalize_tag(requested_clan_tag)}_{preparation_start_time}"

    for candidate in (source_war_tag, war_payload.get("tag"), war_payload.get("warTag")):
        normalized = _normalize_tag(candidate)
        if normalized:
            return normalized

    clan_tag = _normalize_tag(war_payload.get("clan", {}).get("tag"))
    opponent_tag = _normalize_tag(war_payload.get("opponent", {}).get("tag"))
    start_key = war_payload.get("startTime") or war_payload.get("preparationStartTime") or war_payload.get("endTime")
    return f"{war_type}:{clan_tag}:{opponent_tag}:{start_key or 'unknown'}"


def _flatten_attacks(war_payload: dict[str, Any]) -> list[dict[str, Any]]:
    flattened: list[dict[str, Any]] = []
    for side_key in ("clan", "opponent"):
        members = war_payload.get(side_key, {}).get("members", []) or []
        for member in members:
            attacker_tag = _normalize_tag(member.get("tag"))
            for attack in member.get("attacks", []) or []:
                flattened.append(
                    {
                        "attack_order": attack.get("order", attack.get("attackOrder")),
                        "attacker_tag": _normalize_tag(attack.get("attackerTag") or attacker_tag),
                        "defender_tag": _normalize_tag(attack.get("defenderTag")),
                        "stars": attack.get("stars", 0),
                        "destruction": float(attack.get("destructionPercentage", attack.get("destruction", 0.0))),
                        "duration_sec": attack.get("duration", attack.get("durationSec")),
                    }
                )
    return flattened


def _attack_fingerprint(attacks: list[dict[str, Any]]) -> tuple[int, int]:
    if not attacks:
        return 0, 0
    max_order = max((attack["attack_order"] or 0) for attack in attacks)
    return len(attacks), max_order


def _resolve_sides(requested_clan_tag: str, war_payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    clan_payload = war_payload.get("clan", {}) or {}
    opponent_payload = war_payload.get("opponent", {}) or {}
    if _normalize_tag(requested_clan_tag) == _normalize_tag(opponent_payload.get("tag")):
        return opponent_payload, clan_payload
    return clan_payload, opponent_payload


def _war_contains_clan(war_payload: dict[str, Any], clan_tag: str) -> bool:
    normalized = _normalize_tag(clan_tag)
    return normalized in {
        _normalize_tag(war_payload.get("clan", {}).get("tag")),
        _normalize_tag(war_payload.get("opponent", {}).get("tag")),
    }


async def _fetch_player_with_limit(
    client: ClashOfClansClient,
    semaphore: asyncio.Semaphore,
    player_tag: str,
) -> dict[str, Any]:
    async with semaphore:
        return await client.get_player(player_tag)


async def _resolve_cwl_war(
    clan_tag: str,
    client: ClashOfClansClient,
) -> tuple[dict[str, Any], str]:
    settings = get_settings()
    group_payload = await client.get_league_group(clan_tag)
    war_tags = [
        tag
        for round_payload in group_payload.get("rounds", []) or []
        for tag in round_payload.get("warTags", []) or []
        if tag and tag != "#0"
    ]
    if not war_tags:
        raise CocNotInWarError("Clan has no CWL wars available")

    semaphore = asyncio.Semaphore(settings.cwl_war_fetch_concurrency)

    async def fetch_war(tag: str) -> tuple[str, dict[str, Any] | Exception]:
        async with semaphore:
            try:
                return tag, await client.get_league_war(tag)
            except Exception as exc:  # noqa: BLE001
                return tag, exc

    results = await asyncio.gather(*(fetch_war(tag) for tag in war_tags))
    candidates: list[tuple[str, dict[str, Any]]] = []

    for war_tag, payload_or_exc in results:
        if isinstance(payload_or_exc, Exception):
            if isinstance(payload_or_exc, CocNotInWarError):
                continue
            raise payload_or_exc
        if _war_contains_clan(payload_or_exc, clan_tag):
            candidates.append((war_tag, payload_or_exc))

    if not candidates:
        raise CocNotInWarError(f"No CWL war found for clan {clan_tag}")

    state_priority = {"inWar": 3, "preparation": 2, "warEnded": 1}
    candidates.sort(
        key=lambda item: (
            state_priority.get(item[1].get("state"), 0),
            item[1].get("startTime") or "",
            item[1].get("endTime") or "",
        ),
        reverse=True,
    )
    return candidates[0][1], candidates[0][0]


async def ingest_clan(
    clan_tag: str,
    db_session: AsyncSession,
    *,
    client: ClashOfClansClient | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    owns_client = client is None
    if client is None:
        client = ClashOfClansClient()

    try:
        clan_payload = await client.get_clan(clan_tag)
        member_tags = [
            _normalize_tag(member.get("tag"))
            for member in clan_payload.get("memberList", []) or []
            if member.get("tag")
        ]
        captured_at = datetime.now(timezone.utc)
        semaphore = asyncio.Semaphore(settings.player_fetch_concurrency)

        results = await asyncio.gather(
            *(_fetch_player_with_limit(client, semaphore, player_tag) for player_tag in member_tags),
            return_exceptions=True,
        )

        snapshot_rows: list[PlayerSnapshot] = []
        failures: list[dict[str, str]] = []
        for player_tag, result in zip(member_tags, results):
            if isinstance(result, Exception):
                logger.warning("Player ingestion failed for %s: %s", player_tag, result)
                failures.append({"player_tag": player_tag, "error": str(result)})
                continue

            snapshot_rows.append(
                PlayerSnapshot(
                    player_tag=_normalize_tag(result.get("tag") or player_tag),
                    captured_at=captured_at,
                    town_hall_level=_extract_town_hall_level(result),
                    war_stars=result.get("warStars"),
                    attack_wins=result.get("attackWins"),
                    trophies=result.get("trophies"),
                    best_trophies=result.get("bestTrophies"),
                    heroes_json=result.get("heroes") or [],
                    troops_json=result.get("troops") or [],
                    spells_json=result.get("spells") or [],
                    raw_json=result,
                )
            )

        db_session.add_all(snapshot_rows)
        await db_session.commit()
        return {
            "clan_tag": _normalize_tag(clan_tag),
            "players_processed": len(snapshot_rows),
            "players_failed": len(failures),
            "failures": failures,
        }
    except Exception:
        await db_session.rollback()
        raise
    finally:
        if owns_client:
            await client.aclose()


async def ingest_war(
    clan_tag: str,
    db_session: AsyncSession,
    *,
    client: ClashOfClansClient | None = None,
) -> dict[str, Any]:
    owns_client = client is None
    if client is None:
        client = ClashOfClansClient()

    requested_clan_tag = _normalize_tag(clan_tag)

    try:
        war_type = "regular"
        source_war_tag: str | None = None
        try:
            war_payload = await client.get_current_war(requested_clan_tag)
            if war_payload.get("state") == "notInWar":
                raise CocNotInWarError("Clan is not in a regular war")
        except CocNotInWarError:
            try:
                war_payload, source_war_tag = await _resolve_cwl_war(requested_clan_tag, client)
                war_type = "cwl"
            except CocNotInWarError:
                return {
                    "war_id": None,
                    "state": "notInWar",
                    "status": "notInWar",
                }

        war_state = war_payload.get("state", "unknown")
        war_id = _derive_war_id(
            war_payload,
            requested_clan_tag=requested_clan_tag,
            war_type=war_type,
            source_war_tag=source_war_tag,
        )
        home_clan, opponent_clan = _resolve_sides(requested_clan_tag, war_payload)

        war_upsert = (
            pg_insert(War)
            .values(
                war_id=war_id,
                war_type=war_type,
                state=war_state,
                clan_tag=_normalize_tag(home_clan.get("tag")),
                opponent_tag=_normalize_tag(opponent_clan.get("tag")),
                team_size=war_payload.get("teamSize"),
                attacks_per_member=war_payload.get("attacksPerMember"),
                start_time=_parse_coc_time(war_payload.get("startTime")),
                end_time=_parse_coc_time(war_payload.get("endTime")),
                raw_json=war_payload,
            )
            .on_conflict_do_update(
                index_elements=[War.war_id],
                set_={
                    "war_type": war_type,
                    "state": war_state,
                    "clan_tag": _normalize_tag(home_clan.get("tag")),
                    "opponent_tag": _normalize_tag(opponent_clan.get("tag")),
                    "team_size": war_payload.get("teamSize"),
                    "attacks_per_member": war_payload.get("attacksPerMember"),
                    "start_time": _parse_coc_time(war_payload.get("startTime")),
                    "end_time": _parse_coc_time(war_payload.get("endTime")),
                    "raw_json": war_payload,
                },
            )
        )
        await db_session.execute(war_upsert)

        attacks = _flatten_attacks(war_payload)
        payload_attack_count, payload_max_attack_order = _attack_fingerprint(attacks)
        existing_count, existing_max_order = (
            await db_session.execute(
                select(
                    func.count(WarAttack.id),
                    func.coalesce(func.max(WarAttack.attack_order), 0),
                ).where(WarAttack.war_id == war_id)
            )
        ).one()

        if existing_count == payload_attack_count and existing_max_order == payload_max_attack_order:
            await db_session.commit()
            return {
                "war_id": war_id,
                "state": war_state,
                "status": "ok",
                "changed": False,
                "attacks_seen": payload_attack_count,
                "attacks_inserted": 0,
            }

        member_rows: list[dict[str, Any]] = []
        for clan_side, clan_payload in (("home", home_clan), ("opponent", opponent_clan)):
            for member in clan_payload.get("members", []) or []:
                member_rows.append(
                    {
                        "war_id": war_id,
                        "clan_side": clan_side,
                        "player_tag": _normalize_tag(member.get("tag")),
                        "map_position": member.get("mapPosition"),
                        "town_hall_level": _extract_town_hall_level(member),
                        "offense_score": None,
                        "defense_score": None,
                        "offense_rating": None,
                        "defense_rating": None,
                    }
                )

        if member_rows:
            member_stmt = pg_insert(WarMember).values(member_rows)
            member_stmt = member_stmt.on_conflict_do_update(
                index_elements=["war_id", "clan_side", "player_tag"],
                set_={
                    "map_position": member_stmt.excluded.map_position,
                    "town_hall_level": member_stmt.excluded.town_hall_level,
                    "offense_score": member_stmt.excluded.offense_score,
                    "defense_score": member_stmt.excluded.defense_score,
                    "offense_rating": member_stmt.excluded.offense_rating,
                    "defense_rating": member_stmt.excluded.defense_rating,
                },
            )
            await db_session.execute(member_stmt)

        inserted_attacks = 0
        if attacks:
            attack_rows = [{"war_id": war_id, **attack} for attack in attacks]
            attack_stmt = pg_insert(WarAttack).values(attack_rows)
            attack_stmt = attack_stmt.on_conflict_do_nothing(
                index_elements=["war_id", "attack_order", "attacker_tag", "defender_tag"]
            ).returning(WarAttack.id)
            inserted_attacks = len((await db_session.execute(attack_stmt)).scalars().all())

        await db_session.commit()
        return {
            "war_id": war_id,
            "state": war_state,
            "status": "ok",
            "changed": True,
            "attacks_seen": payload_attack_count,
            "attacks_inserted": inserted_attacks,
        }
    except Exception:
        await db_session.rollback()
        raise
    finally:
        if owns_client:
            await client.aclose()
