from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import PlayerSnapshot, PlayerWarRating, PredictionRun, War, WarAttack, WarMember
from backend.app.db.session import get_db_session
from backend.app.features.clan_features import build_clan_features
from backend.app.features.player_features import build_player_features
from backend.app.features.war_state_features import build_war_state_features
from backend.app.ingestion.coc_client import CocApiError, CocNotInWarError, CocPrivateDataError
from backend.app.ingestion.ingest import ingest_clan, ingest_war
from backend.app.models.attack_model import AttackOutcomeModel
from backend.app.models.heuristic_predictor import HeuristicPredictor
from backend.app.models.rating import PlayerRatingSystem, recompute_prediction_accuracy
from backend.app.simulation.simulator import WarSimulator

router = APIRouter(tags=["wars", "ingest"])
DEFAULT_MODEL_VERSION = "heuristic-v1"
TRAINED_ATTACK_MODEL_PATH = Path(__file__).resolve().parents[4] / "models" / "attack_model_v1.joblib"
logger = logging.getLogger(__name__)


def _normalize_tag(tag: str | None) -> str:
    return (tag or "").strip().upper()


def _is_montecarlo_version(model_version: str) -> bool:
    normalized = str(model_version or DEFAULT_MODEL_VERSION).lower()
    return normalized.startswith("montecarlo-") or normalized >= "montecarlo-v1"


async def _load_latest_player_snapshot(
    player_tag: str,
    db_session: AsyncSession,
    *,
    war_time: datetime | None = None,
) -> PlayerSnapshot | None:
    stmt = select(PlayerSnapshot).where(PlayerSnapshot.player_tag == _normalize_tag(player_tag))
    if war_time is not None:
        stmt = stmt.where(PlayerSnapshot.captured_at <= war_time)
    stmt = stmt.order_by(PlayerSnapshot.captured_at.desc()).limit(1)
    snapshot = (await db_session.execute(stmt)).scalar_one_or_none()
    if snapshot is not None or war_time is None:
        return snapshot

    fallback_stmt = (
        select(PlayerSnapshot)
        .where(PlayerSnapshot.player_tag == _normalize_tag(player_tag))
        .order_by(PlayerSnapshot.captured_at.desc())
        .limit(1)
    )
    return (await db_session.execute(fallback_stmt)).scalar_one_or_none()


def _fallback_snapshot_payload(member: WarMember) -> dict[str, Any]:
    return {
        "player_tag": member.player_tag,
        "town_hall_level": member.town_hall_level or 1,
        "war_stars": 0,
        "attack_wins": 0,
        "heroes_json": [],
        "troops_json": [],
        "spells_json": [],
    }


def _resolve_home_payloads(war: War) -> tuple[dict[str, Any], dict[str, Any]]:
    raw = war.raw_json or {}
    clan_payload = raw.get("clan", {}) or {}
    opponent_payload = raw.get("opponent", {}) or {}
    if _normalize_tag(clan_payload.get("tag")) == _normalize_tag(war.clan_tag):
        return clan_payload, opponent_payload
    return opponent_payload, clan_payload


async def _build_side_feature_bundle(
    war_members: list[WarMember],
    db_session: AsyncSession,
    *,
    war_time: datetime | None = None,
    prefer_ratings: bool = True,
) -> tuple[list[dict[str, Any]], dict[str, float]]:
    player_features: list[dict[str, Any]] = []
    player_tags = [_normalize_tag(member.player_tag) for member in war_members if member.player_tag]
    rating_map: dict[str, PlayerWarRating] = {}
    if prefer_ratings and player_tags:
        ratings = (
            await db_session.execute(
                select(PlayerWarRating).where(PlayerWarRating.player_tag.in_(player_tags))
            )
        ).scalars().all()
        rating_map = {rating.player_tag: rating for rating in ratings}

    for member in war_members:
        normalized_tag = _normalize_tag(member.player_tag)
        snapshot = await _load_latest_player_snapshot(normalized_tag, db_session, war_time=war_time)
        if snapshot is None:
            logger.warning(
                "Missing player snapshot for %s in war bundle; using war-member fallback payload",
                normalized_tag,
            )
        features = build_player_features(snapshot or _fallback_snapshot_payload(member))
        rating = rating_map.get(normalized_tag)
        features["map_position"] = member.map_position or 0
        features["offense_score"] = float(
            member.offense_score if member.offense_score is not None else float(features["composite_offense"]) * 1500.0
        )
        features["defense_score"] = float(
            member.defense_score if member.defense_score is not None else float(features["composite_defense"]) * 1500.0
        )
        if rating is not None:
            if rating.composite_offense is not None:
                features["composite_offense"] = float(rating.composite_offense)
            if rating.composite_defense is not None:
                features["composite_defense"] = float(rating.composite_defense)
            features["offense_rating"] = float(rating.offense_rating)
            features["defense_rating"] = float(rating.defense_rating)
            features["rating_source"] = "player_war_rating"
        else:
            features["offense_rating"] = float(
                member.offense_rating if member.offense_rating is not None else float(features["composite_offense"]) * 1500.0
            )
            features["defense_rating"] = float(
                member.defense_rating if member.defense_rating is not None else float(features["composite_defense"]) * 1500.0
            )
            features["rating_source"] = "war_member" if (member.offense_rating is not None or member.defense_rating is not None) else "score_estimate"
        player_features.append(features)

    clan_features = build_clan_features(player_features)
    clan_features["team_size"] = len(war_members)
    clan_features["member_count"] = len(war_members)
    avg_th = clan_features.get("avg_th", 1.0)
    for member in player_features:
        member["clan_avg_th"] = float(avg_th)
        member["th_delta_from_avg"] = float(member.get("town_hall_level", 1)) - float(avg_th)
    return player_features, clan_features


def _enriched_war_payload(
    war: War,
    home_payload: dict[str, Any],
    opp_payload: dict[str, Any],
    home_player_features: list[dict[str, Any]],
    opp_player_features: list[dict[str, Any]],
) -> dict[str, Any]:
    home_members = [
        {
            "tag": member.get("player_tag"),
            "offense_rating": member.get("offense_rating"),
            "defense_rating": member.get("defense_rating"),
            "offense_score": member.get("offense_score"),
            "defense_score": member.get("defense_score"),
            "composite_offense": member.get("composite_offense"),
            "composite_defense": member.get("composite_defense"),
            "rating_source": member.get("rating_source"),
        }
        for member in home_player_features
    ]
    opp_members = [
        {
            "tag": member.get("player_tag"),
            "offense_rating": member.get("offense_rating"),
            "defense_rating": member.get("defense_rating"),
            "offense_score": member.get("offense_score"),
            "defense_score": member.get("defense_score"),
            "composite_offense": member.get("composite_offense"),
            "composite_defense": member.get("composite_defense"),
            "rating_source": member.get("rating_source"),
        }
        for member in opp_player_features
    ]
    return {
        "teamSize": war.team_size or len(home_members),
        "attacksPerMember": war.attacks_per_member or 2,
        "home": {
            "tag": war.clan_tag,
            "stars": home_payload.get("stars", 0),
            "destructionPercentage": home_payload.get("destructionPercentage", home_payload.get("destruction", 0.0)),
            "members": home_members,
        },
        "opponent": {
            "tag": war.opponent_tag,
            "stars": opp_payload.get("stars", 0),
            "destructionPercentage": opp_payload.get("destructionPercentage", opp_payload.get("destruction", 0.0)),
            "members": opp_members,
        },
    }


def _serialize_attacks(attacks: list[WarAttack], home_tags: set[str], opp_tags: set[str]) -> list[dict[str, Any]]:
    serialized: list[dict[str, Any]] = []
    for attack in attacks:
        attacker_tag = _normalize_tag(attack.attacker_tag)
        clan_side = "home" if attacker_tag in home_tags else "opponent" if attacker_tag in opp_tags else None
        serialized.append(
            {
                "attack_order": attack.attack_order,
                "attacker_tag": attacker_tag,
                "defender_tag": _normalize_tag(attack.defender_tag),
                "stars": attack.stars,
                "destruction": float(attack.destruction),
                "clan_side": clan_side,
                "created_at": attack.created_at.isoformat() if attack.created_at else None,
            }
        )
    return serialized


def _count_attacks_by_attacker(attacks: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for attack in attacks:
        attacker_tag = _normalize_tag(attack.get("attacker_tag"))
        if attacker_tag:
            counts[attacker_tag] = counts.get(attacker_tag, 0) + 1
    return counts


def _best_damage_maps(completed_attacks: list[dict[str, Any]]) -> tuple[dict[str, float], dict[str, float]]:
    home_damage: dict[str, float] = {}
    opp_damage: dict[str, float] = {}
    for attack in completed_attacks:
        side = str(attack.get("clan_side") or "")
        defender_tag = _normalize_tag(attack.get("defender_tag"))
        if not defender_tag:
            continue
        if side == "home":
            home_damage[defender_tag] = max(home_damage.get(defender_tag, 0.0), float(attack.get("destruction", 0.0) or 0.0))
        elif side == "opponent":
            opp_damage[defender_tag] = max(opp_damage.get(defender_tag, 0.0), float(attack.get("destruction", 0.0) or 0.0))
    return home_damage, opp_damage


def _build_simulation_war_state(
    war: War,
    home_payload: dict[str, Any],
    opp_payload: dict[str, Any],
    home_player_features: list[dict[str, Any]],
    opp_player_features: list[dict[str, Any]],
    completed_attacks: list[dict[str, Any]],
    attacks_per_member: int,
) -> dict[str, Any]:
    home_attack_counts = _count_attacks_by_attacker(
        [attack for attack in completed_attacks if attack.get("clan_side") == "home"]
    )
    opp_attack_counts = _count_attacks_by_attacker(
        [attack for attack in completed_attacks if attack.get("clan_side") == "opponent"]
    )

    home_members = []
    for member in home_player_features:
        tag = _normalize_tag(str(member.get("player_tag") or ""))
        used = home_attack_counts.get(tag, 0)
        home_members.append(
            {
                "player_tag": tag,
                "map_position": int(member.get("map_position", 0) or 0),
                "town_hall_level": int(member.get("town_hall_level", 1) or 1),
                "clan_avg_th": float(member.get("clan_avg_th", member.get("town_hall_level", 1))),
                "th_delta_from_avg": float(member.get("th_delta_from_avg", 0.0) or 0.0),
                "hero_score": float(member.get("hero_score", 0.0) or 0.0),
                "troop_score": float(member.get("troop_score", 0.0) or 0.0),
                "spell_score": float(member.get("spell_score", 0.0) or 0.0),
                "offense_score": float(member.get("offense_score", 0.0) or 0.0),
                "defense_score": float(member.get("defense_score", 0.0) or 0.0),
                "offense_rating": float(member.get("offense_rating", 0.0) or 0.0),
                "defense_rating": float(member.get("defense_rating", 0.0) or 0.0),
                "composite_offense": float(member.get("composite_offense", 0.0) or 0.0),
                "composite_defense": float(member.get("composite_defense", 0.0) or 0.0),
                "attacks_used": used,
                "attacks_remaining": max(attacks_per_member - used, 0),
            }
        )

    opp_members = []
    for member in opp_player_features:
        tag = _normalize_tag(str(member.get("player_tag") or ""))
        used = opp_attack_counts.get(tag, 0)
        opp_members.append(
            {
                "player_tag": tag,
                "map_position": int(member.get("map_position", 0) or 0),
                "town_hall_level": int(member.get("town_hall_level", 1) or 1),
                "clan_avg_th": float(member.get("clan_avg_th", member.get("town_hall_level", 1))),
                "th_delta_from_avg": float(member.get("th_delta_from_avg", 0.0) or 0.0),
                "hero_score": float(member.get("hero_score", 0.0) or 0.0),
                "troop_score": float(member.get("troop_score", 0.0) or 0.0),
                "spell_score": float(member.get("spell_score", 0.0) or 0.0),
                "offense_score": float(member.get("offense_score", 0.0) or 0.0),
                "defense_score": float(member.get("defense_score", 0.0) or 0.0),
                "offense_rating": float(member.get("offense_rating", 0.0) or 0.0),
                "defense_rating": float(member.get("defense_rating", 0.0) or 0.0),
                "composite_offense": float(member.get("composite_offense", 0.0) or 0.0),
                "composite_defense": float(member.get("composite_defense", 0.0) or 0.0),
                "attacks_used": used,
                "attacks_remaining": max(attacks_per_member - used, 0),
            }
        )

    return {
        "team_size": int(war.team_size or max(len(home_members), len(opp_members), 1)),
        "home_members": home_members,
        "opp_members": opp_members,
        "completed_attacks": [
            {
                "attacker_tag": _normalize_tag(attack.get("attacker_tag")),
                "defender_tag": _normalize_tag(attack.get("defender_tag")),
                "stars": int(attack.get("stars", 0) or 0),
                "destruction": float(attack.get("destruction", 0.0) or 0.0),
                "clan_side": attack.get("clan_side"),
            }
            for attack in completed_attacks
        ],
        "current_home_stars": float(home_payload.get("stars", 0) or 0.0),
        "current_opp_stars": float(opp_payload.get("stars", 0) or 0.0),
        "current_home_destruction": float(home_payload.get("destructionPercentage", home_payload.get("destruction", 0.0)) or 0.0),
        "current_opp_destruction": float(opp_payload.get("destructionPercentage", opp_payload.get("destruction", 0.0)) or 0.0),
    }


def _build_heuristic_attack_model():
    def attack_model(attacker_features: dict[str, Any], defender_features: dict[str, Any]) -> dict[str, float]:
        attacker_offense = float(attacker_features.get("offense_rating", attacker_features.get("offense_score", attacker_features.get("composite_offense", 0.0) * 1500.0)) or 0.0)
        defender_defense = float(defender_features.get("defense_rating", defender_features.get("defense_score", defender_features.get("composite_defense", 0.0) * 1500.0)) or 0.0)
        attacker_th = float(attacker_features.get("town_hall_level", 1) or 1.0)
        defender_th = float(defender_features.get("town_hall_level", 1) or 1.0)
        attacker_comp = float(attacker_features.get("composite_offense", 0.0) or 0.0)
        defender_comp = float(defender_features.get("composite_defense", 0.0) or 0.0)

        latent = ((attacker_offense - defender_defense) / 400.0) + ((attacker_th - defender_th) * 0.18) + ((attacker_comp - defender_comp) * 1.25)
        p3 = 1.0 / (1.0 + (2.718281828 ** (-(latent - 0.35) * 2.1)))
        p2_plus = 1.0 / (1.0 + (2.718281828 ** (-(latent + 0.10) * 1.8)))
        p1_plus = 1.0 / (1.0 + (2.718281828 ** (-(latent + 0.75) * 1.4)))

        p3 = max(0.0, min(1.0, p3))
        p2_plus = max(p3, min(1.0, p2_plus))
        p1_plus = max(p2_plus, min(1.0, p1_plus))
        p0 = max(0.0, 1.0 - p1_plus)
        p1 = max(0.0, p1_plus - p2_plus)
        p2 = max(0.0, p2_plus - p3)
        normalization = max(p0 + p1 + p2 + p3, 1e-9)
        p0 /= normalization
        p1 /= normalization
        p2 /= normalization
        p3 /= normalization
        exp_stars = p1 + (2.0 * p2) + (3.0 * p3)
        exp_destruction = min(max((18.0 + (exp_stars * 27.0) + (latent * 8.0)), 0.0), 100.0)
        return {
            "p0": round(p0, 6),
            "p1": round(p1, 6),
            "p2": round(p2, 6),
            "p3": round(p3, 6),
            "exp_destruction": round(exp_destruction, 6),
            "expected_stars": round(exp_stars, 6),
        }

    return attack_model


def _load_attack_model(model_version: str) -> tuple[Any, str]:
    if _is_montecarlo_version(model_version) and TRAINED_ATTACK_MODEL_PATH.exists():
        try:
            return AttackOutcomeModel.load(str(TRAINED_ATTACK_MODEL_PATH)), "attack_model_v1"
        except Exception:
            pass
    return _build_heuristic_attack_model(), "heuristic_fallback"


def _build_attack_context(
    attacker: dict[str, Any],
    defender: dict[str, Any],
    *,
    next_attack_order: int,
    base_already_damaged_pct: float,
) -> tuple[dict[str, Any], dict[str, Any]]:
    attacker_ctx = dict(attacker)
    defender_ctx = dict(defender)
    th_delta = float(attacker_ctx.get("town_hall_level", 1)) - float(defender_ctx.get("town_hall_level", 1))
    attacker_ctx["matchup_type"] = "uphit" if th_delta > 0 else "downhit" if th_delta < 0 else "mirror"
    attacker_ctx["position_delta"] = int(attacker_ctx.get("map_position", 0) or 0) - int(defender_ctx.get("map_position", 0) or 0)
    attacker_ctx["attack_order"] = next_attack_order
    attacker_ctx["is_cleanup"] = base_already_damaged_pct > 0.0
    attacker_ctx["base_already_damaged_pct"] = float(base_already_damaged_pct)
    defender_ctx["base_already_damaged_pct"] = float(base_already_damaged_pct)
    defender_ctx["is_cleanup"] = base_already_damaged_pct > 0.0
    defender_ctx["attack_order"] = next_attack_order
    return attacker_ctx, defender_ctx


def _predict_attack_outcome(attack_model: Any, attacker_ctx: dict[str, Any], defender_ctx: dict[str, Any]) -> dict[str, Any]:
    if hasattr(attack_model, "predict"):
        return attack_model.predict(attacker_ctx, defender_ctx)
    return attack_model(attacker_ctx, defender_ctx)


def _compute_outcome_summary(home_payload: dict[str, Any], opp_payload: dict[str, Any]) -> dict[str, float | str]:
    home_stars = float(home_payload.get("stars", 0) or 0.0)
    opp_stars = float(opp_payload.get("stars", 0) or 0.0)
    home_destruction = float(home_payload.get("destructionPercentage", home_payload.get("destruction", 0.0)) or 0.0)
    opp_destruction = float(opp_payload.get("destructionPercentage", opp_payload.get("destruction", 0.0)) or 0.0)

    if home_stars > opp_stars or (home_stars == opp_stars and home_destruction > opp_destruction):
        outcome = "win"
        actual_value = 1.0
    elif opp_stars > home_stars or (home_stars == opp_stars and opp_destruction > home_destruction):
        outcome = "loss"
        actual_value = 0.0
    else:
        outcome = "draw"
        actual_value = 0.5

    return {
        "outcome": outcome,
        "actual_value": actual_value,
        "home_stars": home_stars,
        "opp_stars": opp_stars,
        "home_destruction": home_destruction,
        "opp_destruction": opp_destruction,
    }


async def _upsert_prediction_run(
    war_id: str,
    model_version: str,
    prediction: dict[str, Any],
    db_session: AsyncSession,
) -> PredictionRun:
    existing = (
        await db_session.execute(
            select(PredictionRun)
            .where(
                PredictionRun.war_id == war_id,
                PredictionRun.model_version == model_version,
            )
            .order_by(PredictionRun.generated_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if existing is None:
        existing = PredictionRun(
            war_id=war_id,
            generated_at=now,
            model_version=model_version,
            win_prob_home=float(prediction["win_prob"]),
            exp_home_stars=float(prediction["exp_home_stars"]),
            exp_opp_stars=float(prediction["exp_opp_stars"]),
            exp_home_destruction=float(prediction["exp_home_destruction"]),
            exp_opp_destruction=float(prediction["exp_opp_destruction"]),
            calibration_bucket=None,
        )
        db_session.add(existing)
    else:
        existing.generated_at = now
        existing.win_prob_home = float(prediction["win_prob"])
        existing.exp_home_stars = float(prediction["exp_home_stars"])
        existing.exp_opp_stars = float(prediction["exp_opp_stars"])
        existing.exp_home_destruction = float(prediction["exp_home_destruction"])
        existing.exp_opp_destruction = float(prediction["exp_opp_destruction"])

    await db_session.commit()
    await db_session.refresh(existing)
    return existing


def _serialize_prediction_run(prediction_run: PredictionRun | None) -> dict[str, Any] | None:
    if prediction_run is None:
        return None

    return {
        "id": prediction_run.id,
        "war_id": prediction_run.war_id,
        "generated_at": prediction_run.generated_at.isoformat() if prediction_run.generated_at else None,
        "model_version": prediction_run.model_version,
        "win_prob_home": float(prediction_run.win_prob_home),
        "exp_home_stars": float(prediction_run.exp_home_stars),
        "exp_opp_stars": float(prediction_run.exp_opp_stars),
        "exp_home_destruction": float(prediction_run.exp_home_destruction),
        "exp_opp_destruction": float(prediction_run.exp_opp_destruction),
        "calibration_bucket": prediction_run.calibration_bucket,
    }


def _translate_ingest_error(exc: Exception) -> HTTPException:
    if isinstance(exc, CocNotInWarError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, CocPrivateDataError):
        return HTTPException(status_code=403, detail=str(exc))
    if isinstance(exc, CocApiError):
        return HTTPException(status_code=502, detail=str(exc))
    return HTTPException(status_code=500, detail=str(exc))


@router.get("/wars/{war_id}/debug")
async def get_war_debug(
    war_id: str,
    db_session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    war = await db_session.get(War, war_id)
    if war is None:
        raise HTTPException(status_code=404, detail=f"War {war_id} was not found")

    war_members = (
        await db_session.execute(select(WarMember).where(WarMember.war_id == war_id))
    ).scalars().all()
    home_members = [member for member in war_members if member.clan_side == "home"]
    opp_members = [member for member in war_members if member.clan_side == "opponent"]

    attacks_logged = int(
        (
            await db_session.execute(
                select(func.count(WarAttack.id)).where(WarAttack.war_id == war_id)
            )
        ).scalar_one()
        or 0
    )

    home_tags = [_normalize_tag(member.player_tag) for member in home_members if member.player_tag]
    player_snapshots = 0
    if home_tags:
        player_snapshots = int(
            (
                await db_session.execute(
                    select(func.count(PlayerSnapshot.id)).where(PlayerSnapshot.player_tag.in_(home_tags))
                )
            ).scalar_one()
            or 0
        )

    latest_prediction = (
        await db_session.execute(
            select(PredictionRun)
            .where(PredictionRun.war_id == war_id)
            .order_by(PredictionRun.generated_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    _, home_clan_features = await _build_side_feature_bundle(home_members, db_session)
    _, opp_clan_features = await _build_side_feature_bundle(opp_members, db_session)

    return {
        "war": {
            "war_id": war.war_id,
            "state": war.state,
            "clan_tag": war.clan_tag,
            "opponent_tag": war.opponent_tag,
            "team_size": war.team_size,
            "attacks_per_member": war.attacks_per_member,
            "start_time": war.start_time.isoformat() if war.start_time else None,
        },
        "members_home": len(home_members),
        "members_opp": len(opp_members),
        "attacks_logged": attacks_logged,
        "player_snapshots": player_snapshots,
        "latest_prediction": _serialize_prediction_run(latest_prediction),
        "feature_check": {
            "home_clan_features": home_clan_features,
            "opp_clan_features": opp_clan_features,
        },
    }


@router.get("/wars/{war_id}/forecast")
async def get_war_forecast(
    war_id: str,
    model_version: str = DEFAULT_MODEL_VERSION,
    db_session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    war = await db_session.get(War, war_id)
    if war is None:
        raise HTTPException(status_code=404, detail=f"War {war_id} was not found")

    war_members = (
        await db_session.execute(select(WarMember).where(WarMember.war_id == war_id))
    ).scalars().all()
    if not war_members:
        raise HTTPException(status_code=400, detail="No war members found. Ingest the war before forecasting.")

    home_members = [member for member in war_members if member.clan_side == "home"]
    opp_members = [member for member in war_members if member.clan_side == "opponent"]
    home_player_features, home_clan_features = await _build_side_feature_bundle(home_members, db_session)
    opp_player_features, opp_clan_features = await _build_side_feature_bundle(opp_members, db_session)

    team_size = war.team_size or max(len(home_members), len(opp_members), 1)
    home_clan_features["team_size"] = team_size
    opp_clan_features["team_size"] = team_size

    predictor = HeuristicPredictor()
    normalized_model_version = model_version or DEFAULT_MODEL_VERSION
    home_payload, opp_payload = _resolve_home_payloads(war)
    attack_model_source = "heuristic_live"
    serialized_attacks: list[dict[str, Any]] = []

    if war.state == "preparation":
        prediction = predictor.predict_pre_war(home_clan_features, opp_clan_features)
        normalized_model_version = DEFAULT_MODEL_VERSION
        attack_model_source = "heuristic_prewar"
    else:
        enriched_war = _enriched_war_payload(
            war,
            home_payload,
            opp_payload,
            home_player_features,
            opp_player_features,
        )
        attacks = (
            await db_session.execute(
                select(WarAttack)
                .where(WarAttack.war_id == war_id)
                .order_by(WarAttack.attack_order.asc().nullslast(), WarAttack.id.asc())
            )
        ).scalars().all()
        home_tags = {_normalize_tag(member.player_tag) for member in home_members}
        opp_tags = {_normalize_tag(member.player_tag) for member in opp_members}
        serialized_attacks = _serialize_attacks(attacks, home_tags, opp_tags)
        war_state_features = build_war_state_features(enriched_war, serialized_attacks)
        war_state_features["current_home_stars"] = float(enriched_war["home"]["stars"] or 0.0)
        war_state_features["current_opp_stars"] = float(enriched_war["opponent"]["stars"] or 0.0)
        war_state_features["current_home_destruction"] = float(enriched_war["home"]["destructionPercentage"] or 0.0)
        war_state_features["current_opp_destruction"] = float(enriched_war["opponent"]["destructionPercentage"] or 0.0)

        if _is_montecarlo_version(normalized_model_version):
            attack_model, attack_model_source = _load_attack_model(normalized_model_version)
            simulation_war_state = _build_simulation_war_state(
                war,
                home_payload,
                opp_payload,
                home_player_features,
                opp_player_features,
                serialized_attacks,
                attacks_per_member=war.attacks_per_member or 2,
            )
            prediction = predictor.predict_live(
                simulation_war_state,
                home_clan_features,
                opp_clan_features,
                model_version=normalized_model_version,
                attack_model=attack_model,
                policy="heuristic",
                simulator=WarSimulator(),
            )
        else:
            prediction = predictor.predict_live(
                war_state_features,
                home_clan_features,
                opp_clan_features,
                model_version=DEFAULT_MODEL_VERSION,
            )
            normalized_model_version = DEFAULT_MODEL_VERSION
            attack_model_source = "heuristic_live"

    saved_run: PredictionRun | None = None
    try:
        saved_run = await _upsert_prediction_run(war_id, normalized_model_version, prediction, db_session)
    except Exception:
        logger.exception(
            "Failed to persist prediction_run for war %s with model %s",
            war_id,
            normalized_model_version,
        )
        await db_session.rollback()

    response = {
        "war_id": war_id,
        "state": war.state,
        "team_size": team_size,
        "win_prob_home": float(saved_run.win_prob_home) if saved_run is not None else float(prediction["win_prob"]),
        "exp_home_stars": float(saved_run.exp_home_stars) if saved_run is not None else float(prediction["exp_home_stars"]),
        "exp_opp_stars": float(saved_run.exp_opp_stars) if saved_run is not None else float(prediction["exp_opp_stars"]),
        "exp_home_destruction": float(saved_run.exp_home_destruction) if saved_run is not None else float(prediction["exp_home_destruction"]),
        "exp_opp_destruction": float(saved_run.exp_opp_destruction) if saved_run is not None else float(prediction["exp_opp_destruction"]),
        "model_version": normalized_model_version,
        "confidence": prediction["confidence"],
        "attack_model_source": attack_model_source,
        "completed_attacks": serialized_attacks,
    }
    if "star_distribution_home" in prediction:
        response["star_distribution_home"] = prediction["star_distribution_home"]
    if "swing_attacks" in prediction:
        response["swing_attacks"] = prediction["swing_attacks"]
    return response


@router.get("/wars/{war_id}/matchups")
async def get_war_matchups(
    war_id: str,
    model_version: str = "montecarlo-v1",
    db_session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    war = await db_session.get(War, war_id)
    if war is None:
        raise HTTPException(status_code=404, detail=f"War {war_id} was not found")

    war_members = (
        await db_session.execute(select(WarMember).where(WarMember.war_id == war_id))
    ).scalars().all()
    if not war_members:
        raise HTTPException(status_code=400, detail="No war members found. Ingest the war before requesting matchups.")

    home_members = [member for member in war_members if member.clan_side == "home"]
    opp_members = [member for member in war_members if member.clan_side == "opponent"]
    home_player_features, _ = await _build_side_feature_bundle(home_members, db_session)
    opp_player_features, _ = await _build_side_feature_bundle(opp_members, db_session)

    attacks = (
        await db_session.execute(
            select(WarAttack)
            .where(WarAttack.war_id == war_id)
            .order_by(WarAttack.attack_order.asc().nullslast(), WarAttack.id.asc())
        )
    ).scalars().all()
    home_tags = {_normalize_tag(member.player_tag) for member in home_members}
    opp_tags = {_normalize_tag(member.player_tag) for member in opp_members}
    serialized_attacks = _serialize_attacks(attacks, home_tags, opp_tags)
    next_attack_order = len(serialized_attacks) + 1
    home_attack_counts = _count_attacks_by_attacker([attack for attack in serialized_attacks if attack.get("clan_side") == "home"])
    opp_attack_counts = _count_attacks_by_attacker([attack for attack in serialized_attacks if attack.get("clan_side") == "opponent"])
    home_damage_map, opp_damage_map = _best_damage_maps(serialized_attacks)
    attack_model, attack_model_source = _load_attack_model(model_version)
    attacks_per_member = war.attacks_per_member or 2

    def build_pairs(attackers: list[dict[str, Any]], defenders: list[dict[str, Any]], side: str, attack_counts: dict[str, int], damage_map: dict[str, float]) -> list[dict[str, Any]]:
        pairs: list[dict[str, Any]] = []
        for attacker in attackers:
            attacker_tag = _normalize_tag(str(attacker.get("player_tag") or ""))
            attacks_remaining = max(attacks_per_member - attack_counts.get(attacker_tag, 0), 0)
            if attacks_remaining <= 0:
                continue
            for defender in defenders:
                defender_tag = _normalize_tag(str(defender.get("player_tag") or ""))
                base_damage = float(damage_map.get(defender_tag, 0.0))
                attacker_ctx, defender_ctx = _build_attack_context(
                    attacker,
                    defender,
                    next_attack_order=next_attack_order,
                    base_already_damaged_pct=base_damage,
                )
                outcome = _predict_attack_outcome(attack_model, attacker_ctx, defender_ctx)
                pairs.append(
                    {
                        "side": side,
                        "attacker_tag": attacker_tag,
                        "defender_tag": defender_tag,
                        "attacks_remaining": attacks_remaining,
                        "base_already_damaged_pct": round(base_damage, 6),
                        "p0": float(outcome["p0"]),
                        "p1": float(outcome["p1"]),
                        "p2": float(outcome["p2"]),
                        "p3": float(outcome["p3"]),
                        "expected_stars": float(outcome.get("expected_stars", 0.0)),
                        "exp_destruction": float(outcome["exp_destruction"]),
                    }
                )
        return pairs

    home_matchups = build_pairs(home_player_features, opp_player_features, "home", home_attack_counts, home_damage_map)
    opp_matchups = build_pairs(opp_player_features, home_player_features, "opponent", opp_attack_counts, opp_damage_map)
    return {
        "war_id": war_id,
        "model_version": model_version,
        "attack_model_source": attack_model_source,
        "home_matchups": home_matchups,
        "opp_matchups": opp_matchups,
    }


@router.get("/wars/{war_id}/roster")
async def get_war_roster(
    war_id: str,
    db_session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    war = await db_session.get(War, war_id)
    if war is None:
        raise HTTPException(status_code=404, detail=f"War {war_id} was not found")

    war_members = (
        await db_session.execute(select(WarMember).where(WarMember.war_id == war_id))
    ).scalars().all()
    if not war_members:
        raise HTTPException(status_code=400, detail="No war members found. Ingest the war before requesting roster data.")

    home_members = [member for member in war_members if member.clan_side == "home"]
    opp_members = [member for member in war_members if member.clan_side == "opponent"]
    home_player_features, _ = await _build_side_feature_bundle(home_members, db_session)
    opp_player_features, _ = await _build_side_feature_bundle(opp_members, db_session)
    home_payload, opp_payload = _resolve_home_payloads(war)

    attacks = (
        await db_session.execute(
            select(WarAttack)
            .where(WarAttack.war_id == war_id)
            .order_by(WarAttack.attack_order.asc().nullslast(), WarAttack.id.asc())
        )
    ).scalars().all()
    home_tags = {_normalize_tag(member.player_tag) for member in home_members}
    opp_tags = {_normalize_tag(member.player_tag) for member in opp_members}
    serialized_attacks = _serialize_attacks(attacks, home_tags, opp_tags)
    home_attack_counts = _count_attacks_by_attacker([attack for attack in serialized_attacks if attack.get("clan_side") == "home"])
    opp_attack_counts = _count_attacks_by_attacker([attack for attack in serialized_attacks if attack.get("clan_side") == "opponent"])

    home_raw_members = {
        _normalize_tag(member.get("tag")): member
        for member in home_payload.get("members", []) or []
        if member.get("tag")
    }
    opp_raw_members = {
        _normalize_tag(member.get("tag")): member
        for member in opp_payload.get("members", []) or []
        if member.get("tag")
    }

    def serialize_members(features: list[dict[str, Any]], raw_members: dict[str, dict[str, Any]], attack_counts: dict[str, int]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for feature in features:
            tag = _normalize_tag(str(feature.get("player_tag") or ""))
            raw_member = raw_members.get(tag, {})
            attacks_used = int(attack_counts.get(tag, 0))
            attacks_per_member = int(war.attacks_per_member or 2)
            rows.append(
                {
                    "player_tag": tag,
                    "name": raw_member.get("name") or tag,
                    "map_position": int(feature.get("map_position", raw_member.get("mapPosition", 0)) or 0),
                    "town_hall_level": int(feature.get("town_hall_level", raw_member.get("townhallLevel", raw_member.get("townHallLevel", 1))) or 1),
                    "offense_score": float(feature.get("offense_score", 0.0) or 0.0),
                    "defense_score": float(feature.get("defense_score", 0.0) or 0.0),
                    "offense_rating": float(feature.get("offense_rating", 0.0) or 0.0),
                    "defense_rating": float(feature.get("defense_rating", 0.0) or 0.0),
                    "composite_offense": float(feature.get("composite_offense", 0.0) or 0.0),
                    "composite_defense": float(feature.get("composite_defense", 0.0) or 0.0),
                    "attacks_used": attacks_used,
                    "attacks_remaining": max(attacks_per_member - attacks_used, 0),
                    "rating_source": feature.get("rating_source"),
                }
            )
        rows.sort(key=lambda row: (row["map_position"], row["player_tag"]))
        return rows

    return {
        "war_id": war_id,
        "state": war.state,
        "war_type": war.war_type,
        "team_size": int(war.team_size or max(len(home_members), len(opp_members), 1)),
        "attacks_per_member": int(war.attacks_per_member or 2),
        "home": {
            "tag": war.clan_tag,
            "name": home_payload.get("name") or war.clan_tag,
            "members": serialize_members(home_player_features, home_raw_members, home_attack_counts),
        },
        "opponent": {
            "tag": war.opponent_tag,
            "name": opp_payload.get("name") or war.opponent_tag,
            "members": serialize_members(opp_player_features, opp_raw_members, opp_attack_counts),
        },
        "completed_attacks": serialized_attacks,
    }


@router.get("/wars/{war_id}/report")
async def get_war_report(
    war_id: str,
    db_session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    war = await db_session.get(War, war_id)
    if war is None:
        raise HTTPException(status_code=404, detail=f"War {war_id} was not found")

    war_members = (
        await db_session.execute(select(WarMember).where(WarMember.war_id == war_id))
    ).scalars().all()
    if not war_members:
        raise HTTPException(status_code=400, detail="No war members found. Ingest the war before requesting a report.")

    home_members = [member for member in war_members if member.clan_side == "home"]
    opp_members = [member for member in war_members if member.clan_side == "opponent"]
    home_payload, opp_payload = _resolve_home_payloads(war)
    outcome_summary = _compute_outcome_summary(home_payload, opp_payload)

    home_player_features, _ = await _build_side_feature_bundle(
        home_members,
        db_session,
        war_time=war.start_time,
        prefer_ratings=False,
    )
    opp_player_features, _ = await _build_side_feature_bundle(
        opp_members,
        db_session,
        war_time=war.start_time,
        prefer_ratings=False,
    )
    home_feature_map = {
        _normalize_tag(str(feature.get("player_tag") or "")): feature
        for feature in home_player_features
        if feature.get("player_tag")
    }
    opp_feature_map = {
        _normalize_tag(str(feature.get("player_tag") or "")): feature
        for feature in opp_player_features
        if feature.get("player_tag")
    }

    attacks = (
        await db_session.execute(
            select(WarAttack)
            .where(WarAttack.war_id == war_id)
            .order_by(WarAttack.attack_order.asc().nullslast(), WarAttack.id.asc())
        )
    ).scalars().all()
    home_tags = {_normalize_tag(member.player_tag) for member in home_members}
    opp_tags = {_normalize_tag(member.player_tag) for member in opp_members}
    serialized_attacks = _serialize_attacks(attacks, home_tags, opp_tags)

    prediction_runs = (
        await db_session.execute(
            select(PredictionRun)
            .where(PredictionRun.war_id == war_id)
            .order_by(PredictionRun.generated_at.asc())
        )
    ).scalars().all()
    latest_run = prediction_runs[-1] if prediction_runs else None
    predicted_win_prob = float(latest_run.win_prob_home) if latest_run is not None else 0.5
    if predicted_win_prob > 0.55:
        predicted_outcome = "win"
    elif predicted_win_prob < 0.45:
        predicted_outcome = "loss"
    else:
        predicted_outcome = "draw"

    actual_outcome = str(outcome_summary["outcome"])
    if actual_outcome == "draw":
        was_correct = abs(predicted_win_prob - 0.5) <= 0.1
    else:
        was_correct = predicted_outcome == actual_outcome

    home_raw_members = {
        _normalize_tag(member.get("tag")): member
        for member in home_payload.get("members", []) or []
        if member.get("tag")
    }
    player_performance: dict[str, dict[str, Any]] = {}
    for member in home_members:
        normalized_tag = _normalize_tag(member.player_tag)
        feature = home_feature_map.get(normalized_tag, {})
        raw_member = home_raw_members.get(normalized_tag, {})
        player_performance[normalized_tag] = {
            "player_tag": normalized_tag,
            "name": raw_member.get("name") or normalized_tag,
            "map_position": int(member.map_position or feature.get("map_position", raw_member.get("mapPosition", 0)) or 0),
            "town_hall_level": int(
                feature.get(
                    "town_hall_level",
                    member.town_hall_level or raw_member.get("townhallLevel", raw_member.get("townHallLevel", 1)),
                )
                or 1
            ),
            "expected_stars": 0.0,
            "actual_stars": 0,
            "delta": 0.0,
        }

    attack_model, attack_model_source = _load_attack_model("montecarlo-v1")
    home_damage_map: dict[str, float] = {}
    home_attacks = [attack for attack in serialized_attacks if attack.get("clan_side") == "home"]
    for index, attack in enumerate(home_attacks, start=1):
        attacker_tag = _normalize_tag(attack.get("attacker_tag"))
        defender_tag = _normalize_tag(attack.get("defender_tag"))
        attacker_feature = home_feature_map.get(attacker_tag)
        defender_feature = opp_feature_map.get(defender_tag)
        if attacker_feature is None or defender_feature is None:
            continue

        attack_order = int(attack.get("attack_order") or index)
        attacker_ctx, defender_ctx = _build_attack_context(
            attacker_feature,
            defender_feature,
            next_attack_order=attack_order,
            base_already_damaged_pct=float(home_damage_map.get(defender_tag, 0.0)),
        )
        expected_outcome = _predict_attack_outcome(attack_model, attacker_ctx, defender_ctx)
        performance = player_performance.setdefault(
            attacker_tag,
            {
                "player_tag": attacker_tag,
                "name": attacker_tag,
                "map_position": int(attacker_feature.get("map_position", 0) or 0),
                "town_hall_level": int(attacker_feature.get("town_hall_level", 1) or 1),
                "expected_stars": 0.0,
                "actual_stars": 0,
                "delta": 0.0,
            },
        )
        performance["expected_stars"] = float(performance["expected_stars"]) + float(expected_outcome.get("expected_stars", 0.0))
        performance["actual_stars"] = int(performance["actual_stars"]) + int(attack.get("stars", 0) or 0)
        home_damage_map[defender_tag] = max(home_damage_map.get(defender_tag, 0.0), float(attack.get("destruction", 0.0) or 0.0))

    player_rows = list(player_performance.values())
    for row in player_rows:
        row["expected_stars"] = round(float(row["expected_stars"]), 2)
        row["delta"] = round(float(row["actual_stars"]) - float(row["expected_stars"]), 2)
    player_rows.sort(key=lambda row: (row["map_position"], row["player_tag"]))

    ranked_by_delta = sorted(player_rows, key=lambda row: float(row["delta"]), reverse=True)
    top_overperformers = [row["player_tag"] for row in ranked_by_delta[:3]]
    bottom_underperformers = [row["player_tag"] for row in sorted(player_rows, key=lambda row: float(row["delta"]))[:3]]

    return {
        "war_id": war_id,
        "state": war.state,
        "war_type": war.war_type,
        "attacks_per_member": int(war.attacks_per_member or 2),
        "war_date": (war.end_time or war.start_time or datetime.now(timezone.utc)).isoformat(),
        "home_name": home_payload.get("name") or war.clan_tag,
        "opponent_name": opp_payload.get("name") or war.opponent_tag,
        "result": {
            "outcome": actual_outcome,
            "home_stars": int(outcome_summary["home_stars"]),
            "opp_stars": int(outcome_summary["opp_stars"]),
            "home_destruction": round(float(outcome_summary["home_destruction"]), 2),
            "opp_destruction": round(float(outcome_summary["opp_destruction"]), 2),
        },
        "prediction_accuracy": {
            "predicted_outcome": predicted_outcome,
            "actual_outcome": actual_outcome,
            "predicted_win_prob": round(predicted_win_prob, 6),
            "prediction_error": round(abs(predicted_win_prob - float(outcome_summary["actual_value"])), 6),
            "brier_score": round((predicted_win_prob - float(outcome_summary["actual_value"])) ** 2, 6),
            "was_correct": was_correct,
            "model_version": latest_run.model_version if latest_run is not None else DEFAULT_MODEL_VERSION,
        },
        "forecast_timeline": [
            {
                "generated_at": run.generated_at.isoformat(),
                "win_prob_home": float(run.win_prob_home),
            }
            for run in prediction_runs
        ],
        "player_performance": player_rows,
        "top_overperformers": top_overperformers,
        "bottom_underperformers": bottom_underperformers,
        "attack_model_source": attack_model_source,
    }


@router.post("/wars/{war_id}/finalize")
async def finalize_war(
    war_id: str,
    db_session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    rating_system = PlayerRatingSystem()
    try:
        rating_result = await rating_system.update_after_war(war_id, db_session)
        accuracy_result = await recompute_prediction_accuracy(war_id, db_session)
        return {
            "war_id": war_id,
            "rating_update": rating_result,
            "prediction_accuracy": accuracy_result,
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/ingest/clan/{clan_tag}")
async def ingest_clan_endpoint(
    clan_tag: str,
    db_session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    try:
        return await ingest_clan(clan_tag, db_session)
    except Exception as exc:  # noqa: BLE001
        raise _translate_ingest_error(exc) from exc


@router.post("/ingest/war/{clan_tag}")
async def ingest_war_endpoint(
    clan_tag: str,
    db_session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    try:
        result = await ingest_war(clan_tag, db_session)
    except Exception as exc:  # noqa: BLE001
        raise _translate_ingest_error(exc) from exc

    if result.get("status") == "notInWar":
        return JSONResponse(
            status_code=200,
            content={
                "status": "notInWar",
                "message": "This clan is not currently in a war.",
                "war_id": None,
            },
        )

    return {
        "status": "ok",
        "war_id": result.get("war_id"),
        "state": result.get("state"),
    }


