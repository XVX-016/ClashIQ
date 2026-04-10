from __future__ import annotations

import json
import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from redis.asyncio import Redis
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import PredictionRun, War, WarAttack, WarMember
from backend.app.db.session import get_db_session
from backend.app.ingestion.coc_client import ClashOfClansClient, CocApiError, CocPrivateDataError
from backend.app.settings import get_settings

router = APIRouter(tags=["clans"])
TAG_PATTERN = re.compile(r"^[0289PYLQGRJCUV]{3,}$", re.IGNORECASE)
SEARCH_WARNING_HEADER = "X-Search-Warning"
SEARCH_WARNING_TEXT = "Some results may be private"
CLAN_INFO_CACHE_TTL_SECONDS = 300


def _normalize_tag(tag: str | None) -> str:
    return (tag or "").strip().upper()


def _looks_like_clan_tag(query: str) -> bool:
    normalized = query.strip().upper()
    if normalized.startswith("#"):
        normalized = normalized[1:]
    return bool(TAG_PATTERN.fullmatch(normalized))


def _serialize_clan_card(clan: dict[str, Any]) -> dict[str, Any]:
    return {
        "tag": _normalize_tag(clan.get("tag")),
        "name": clan.get("name") or "Unknown clan",
        "clan_level": int(clan.get("clanLevel", 0) or 0),
        "member_count": int(clan.get("members", 0) or 0),
        "war_league": ((clan.get("warLeague") or {}).get("name") or "Unranked"),
    }


def _serialize_war_summary(war: War | None) -> dict[str, Any] | None:
    if war is None:
        return None

    raw = war.raw_json or {}
    clan_payload = raw.get("clan", {}) or {}
    opponent_payload = raw.get("opponent", {}) or {}
    home_payload = clan_payload if _normalize_tag(clan_payload.get("tag")) == _normalize_tag(war.clan_tag) else opponent_payload
    opp_payload = opponent_payload if home_payload is clan_payload else clan_payload

    home_stars = int(home_payload.get("stars", 0) or 0)
    opp_stars = int(opp_payload.get("stars", 0) or 0)
    if home_stars > opp_stars:
        outcome = "win"
        result_label = f"Won {home_stars}* - {opp_stars}*"
    elif home_stars < opp_stars:
        outcome = "loss"
        result_label = f"Lost {home_stars}* - {opp_stars}*"
    else:
        outcome = "draw"
        result_label = f"Draw {home_stars}* - {opp_stars}*"

    return {
        "war_id": war.war_id,
        "state": war.state,
        "outcome": outcome,
        "result_label": result_label,
        "home_stars": home_stars,
        "opp_stars": opp_stars,
    }


async def _load_latest_war(clan_tag: str, db_session: AsyncSession) -> War | None:
    stmt = (
        select(War)
        .where(War.clan_tag == _normalize_tag(clan_tag))
        .order_by(War.start_time.desc().nullslast(), War.end_time.desc().nullslast())
        .limit(1)
    )
    return (await db_session.execute(stmt)).scalar_one_or_none()


def _translate_coc_error(exc: Exception) -> HTTPException:
    if isinstance(exc, CocPrivateDataError):
        return HTTPException(status_code=403, detail=str(exc))
    if isinstance(exc, CocApiError):
        return HTTPException(status_code=502, detail=str(exc))
    return HTTPException(status_code=500, detail=str(exc))


@router.get("/clans/search")
async def search_clans(
    response: Response,
    q: str = Query(..., min_length=1, max_length=50),
    limit: int = Query(10, ge=1, le=20),
) -> dict[str, Any]:
    query = q.strip()
    if not query:
        return {"items": []}

    try:
        async with ClashOfClansClient() as client:
            if query.startswith("#") or _looks_like_clan_tag(query):
                normalized_tag = query if query.startswith("#") else f"#{query}"
                clan = await client.get_clan(normalized_tag)
                return {"items": [_serialize_clan_card(clan)]}

            payload = await client.search_clans(query, limit=limit)
    except CocPrivateDataError:
        response.headers[SEARCH_WARNING_HEADER] = SEARCH_WARNING_TEXT
        return {"items": []}
    except Exception as exc:  # noqa: BLE001
        raise _translate_coc_error(exc) from exc

    return {"items": [_serialize_clan_card(clan) for clan in payload.get("items", []) or []]}


@router.get("/clans/{clan_tag}/info")
async def get_clan_info(
    clan_tag: str,
    db_session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    normalized_tag = _normalize_tag(clan_tag)
    cache_key = f"clashiq:clan-info:{normalized_tag}"
    settings = get_settings()
    redis_client = Redis.from_url(settings.redis_url, encoding="utf-8", decode_responses=True)
    try:
        try:
            cached = await redis_client.get(cache_key)
        except Exception:
            cached = None

        if cached:
            return json.loads(cached)

        async with ClashOfClansClient() as client:
            clan = await client.get_clan(normalized_tag)

        latest_war = await _load_latest_war(normalized_tag, db_session)
        payload = {
            "clan_tag": normalized_tag,
            "name": clan.get("name") or normalized_tag,
            "clan_level": int(clan.get("clanLevel", 0) or 0),
            "member_count": int(clan.get("members", 0) or 0),
            "war_league": ((clan.get("warLeague") or {}).get("name") or "Unranked"),
            "description": clan.get("description") or "",
            "last_war": _serialize_war_summary(latest_war),
        }
        try:
            await redis_client.set(cache_key, json.dumps(payload), ex=CLAN_INFO_CACHE_TTL_SECONDS)
        except Exception:
            pass
        return payload
    except Exception as exc:  # noqa: BLE001
        raise _translate_coc_error(exc) from exc
    finally:
        await redis_client.aclose()


@router.get("/clans/{clan_tag}/wars")
async def get_clan_wars(
    clan_tag: str,
    db_session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    normalized_tag = _normalize_tag(clan_tag)
    wars = (
        await db_session.execute(
            select(War)
            .where(War.clan_tag == normalized_tag)
            .order_by(War.start_time.desc().nullslast(), War.end_time.desc().nullslast())
        )
    ).scalars().all()

    if not wars:
        return {"clan_tag": normalized_tag, "items": []}

    war_ids = [war.war_id for war in wars]

    star_totals: dict[str, dict[str, int]] = {war_id: {"home": 0, "opponent": 0} for war_id in war_ids}
    star_rows = await db_session.execute(
        select(
            WarAttack.war_id,
            WarMember.clan_side,
            func.coalesce(func.sum(WarAttack.stars), 0),
        )
        .select_from(WarAttack)
        .join(
            WarMember,
            and_(
                WarMember.war_id == WarAttack.war_id,
                WarMember.player_tag == WarAttack.attacker_tag,
            ),
        )
        .where(WarAttack.war_id.in_(war_ids))
        .group_by(WarAttack.war_id, WarMember.clan_side)
    )
    for war_id, clan_side, total_stars in star_rows:
        star_totals.setdefault(war_id, {"home": 0, "opponent": 0})[str(clan_side)] = int(total_stars or 0)

    latest_prediction_subquery = (
        select(
            PredictionRun.war_id.label("war_id"),
            PredictionRun.win_prob_home.label("win_prob_home"),
            func.row_number()
            .over(partition_by=PredictionRun.war_id, order_by=PredictionRun.generated_at.desc())
            .label("row_number"),
        )
        .where(PredictionRun.war_id.in_(war_ids))
        .subquery()
    )
    latest_prediction_rows = await db_session.execute(
        select(
            latest_prediction_subquery.c.war_id,
            latest_prediction_subquery.c.win_prob_home,
        ).where(latest_prediction_subquery.c.row_number == 1)
    )
    win_prob_by_war = {
        str(war_id): (float(win_prob) if win_prob is not None else None)
        for war_id, win_prob in latest_prediction_rows
    }

    items = []
    for war in wars:
        totals = star_totals.get(war.war_id, {"home": 0, "opponent": 0})
        items.append(
            {
                "war_id": war.war_id,
                "state": war.state,
                "start_time": war.start_time.isoformat() if war.start_time is not None else None,
                "end_time": war.end_time.isoformat() if war.end_time is not None else None,
                "opponent_tag": war.opponent_tag,
                "home_stars": int(totals.get("home", 0)),
                "opp_stars": int(totals.get("opponent", 0)),
                "win_prob_final": win_prob_by_war.get(war.war_id),
            }
        )

    return {"clan_tag": normalized_tag, "items": items}


@router.post("/clans/{clan_tag}/track")
async def track_clan(
    clan_tag: str,
    db_session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    normalized_tag = _normalize_tag(clan_tag)
    try:
        async with ClashOfClansClient() as client:
            clan = await client.get_clan(normalized_tag)
    except Exception as exc:  # noqa: BLE001
        raise _translate_coc_error(exc) from exc

    latest_war = await _load_latest_war(normalized_tag, db_session)
    return {
        "clan_tag": normalized_tag,
        "name": clan.get("name") or normalized_tag,
        "clan_level": int(clan.get("clanLevel", 0) or 0),
        "member_count": int(clan.get("members", 0) or 0),
        "war_league": ((clan.get("warLeague") or {}).get("name") or "Unranked"),
        "last_war": _serialize_war_summary(latest_war),
    }
