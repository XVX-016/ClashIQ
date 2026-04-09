from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Double, ForeignKey, Index, Integer, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db.base import Base


class PlayerSnapshot(Base):
    __tablename__ = "players_snapshot"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    player_tag: Mapped[str] = mapped_column(Text, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    town_hall_level: Mapped[int | None] = mapped_column(Integer)
    war_stars: Mapped[int | None] = mapped_column(Integer)
    attack_wins: Mapped[int | None] = mapped_column(Integer)
    trophies: Mapped[int | None] = mapped_column(Integer)
    best_trophies: Mapped[int | None] = mapped_column(Integer)
    heroes_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    troops_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    spells_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    raw_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)

    __table_args__ = (
        Index("ix_players_snapshot_player_tag", "player_tag"),
        Index("ix_players_snapshot_captured_at", "captured_at"),
    )


class War(Base):
    __tablename__ = "wars"

    war_id: Mapped[str] = mapped_column(Text, primary_key=True)
    war_type: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False)
    clan_tag: Mapped[str] = mapped_column(Text, nullable=False)
    opponent_tag: Mapped[str] = mapped_column(Text, nullable=False)
    team_size: Mapped[int | None] = mapped_column(Integer)
    attacks_per_member: Mapped[int | None] = mapped_column(Integer)
    start_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    raw_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)

    __table_args__ = (
        Index("ix_wars_clan_tag", "clan_tag"),
        Index("ix_wars_state", "state"),
    )


class WarMember(Base):
    __tablename__ = "war_members"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    war_id: Mapped[str] = mapped_column(ForeignKey("wars.war_id"), nullable=False)
    clan_side: Mapped[str] = mapped_column(Text, nullable=False)
    player_tag: Mapped[str] = mapped_column(Text, nullable=False)
    map_position: Mapped[int | None] = mapped_column(Integer)
    town_hall_level: Mapped[int | None] = mapped_column(Integer)
    offense_score: Mapped[float | None] = mapped_column(Double)
    defense_score: Mapped[float | None] = mapped_column(Double)
    offense_rating: Mapped[float | None] = mapped_column(Double)
    defense_rating: Mapped[float | None] = mapped_column(Double)

    __table_args__ = (
        UniqueConstraint("war_id", "clan_side", "player_tag"),
        Index("ix_war_members_war_id", "war_id"),
        Index("ix_war_members_player_tag", "player_tag"),
    )


class WarAttack(Base):
    __tablename__ = "war_attacks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    war_id: Mapped[str] = mapped_column(ForeignKey("wars.war_id"), nullable=False)
    attack_order: Mapped[int | None] = mapped_column(Integer)
    attacker_tag: Mapped[str] = mapped_column(Text, nullable=False)
    defender_tag: Mapped[str] = mapped_column(Text, nullable=False)
    stars: Mapped[int] = mapped_column(Integer, nullable=False)
    destruction: Mapped[float] = mapped_column(Double, nullable=False)
    duration_sec: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        UniqueConstraint("war_id", "attack_order", "attacker_tag", "defender_tag"),
        Index("ix_war_attacks_war_id", "war_id"),
        Index("ix_war_attacks_attacker_tag", "attacker_tag"),
        Index("ix_war_attacks_defender_tag", "defender_tag"),
    )


class PredictionRun(Base):
    __tablename__ = "prediction_runs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    war_id: Mapped[str] = mapped_column(ForeignKey("wars.war_id"), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    model_version: Mapped[str] = mapped_column(Text, nullable=False)
    win_prob_home: Mapped[float] = mapped_column(Double, nullable=False)
    exp_home_stars: Mapped[float] = mapped_column(Double, nullable=False)
    exp_opp_stars: Mapped[float] = mapped_column(Double, nullable=False)
    exp_home_destruction: Mapped[float] = mapped_column(Double, nullable=False)
    exp_opp_destruction: Mapped[float] = mapped_column(Double, nullable=False)
    calibration_bucket: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        Index("ix_prediction_runs_war_id", "war_id"),
        Index("ix_prediction_runs_generated_at", "generated_at"),
    )


class PlayerWarRating(Base):
    __tablename__ = "player_war_rating"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    player_tag: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    offense_rating: Mapped[float] = mapped_column(Double, nullable=False)
    defense_rating: Mapped[float] = mapped_column(Double, nullable=False)
    games_played: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    composite_offense: Mapped[float | None] = mapped_column(Double)
    composite_defense: Mapped[float | None] = mapped_column(Double)

    __table_args__ = (
        Index("ix_player_war_rating_player_tag", "player_tag", unique=True),
    )
