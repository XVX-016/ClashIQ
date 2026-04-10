"""Initial ClashIQ schema.

Revision ID: 0001_initial
Revises:
Create Date: 2026-04-08 22:00:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "players_snapshot",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("player_tag", sa.Text(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("town_hall_level", sa.Integer(), nullable=True),
        sa.Column("war_stars", sa.Integer(), nullable=True),
        sa.Column("attack_wins", sa.Integer(), nullable=True),
        sa.Column("trophies", sa.Integer(), nullable=True),
        sa.Column("best_trophies", sa.Integer(), nullable=True),
        sa.Column("heroes_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("troops_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("spells_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("raw_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_players_snapshot")),
    )
    op.create_index("ix_players_snapshot_player_tag", "players_snapshot", ["player_tag"], unique=False)
    op.create_index("ix_players_snapshot_captured_at", "players_snapshot", ["captured_at"], unique=False)

    op.create_table(
        "wars",
        sa.Column("war_id", sa.Text(), nullable=False),
        sa.Column("war_type", sa.Text(), nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("clan_tag", sa.Text(), nullable=False),
        sa.Column("opponent_tag", sa.Text(), nullable=False),
        sa.Column("team_size", sa.Integer(), nullable=True),
        sa.Column("attacks_per_member", sa.Integer(), nullable=True),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("raw_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.PrimaryKeyConstraint("war_id", name=op.f("pk_wars")),
    )
    op.create_index("ix_wars_clan_tag", "wars", ["clan_tag"], unique=False)
    op.create_index("ix_wars_state", "wars", ["state"], unique=False)

    op.create_table(
        "war_members",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("war_id", sa.Text(), nullable=False),
        sa.Column("clan_side", sa.Text(), nullable=False),
        sa.Column("player_tag", sa.Text(), nullable=False),
        sa.Column("map_position", sa.Integer(), nullable=True),
        sa.Column("town_hall_level", sa.Integer(), nullable=True),
        sa.Column("offense_score", sa.Double(), nullable=True),
        sa.Column("defense_score", sa.Double(), nullable=True),
        sa.Column("offense_rating", sa.Double(), nullable=True),
        sa.Column("defense_rating", sa.Double(), nullable=True),
        sa.ForeignKeyConstraint(["war_id"], ["wars.war_id"], name=op.f("fk_war_members_war_id_wars")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_war_members")),
        sa.UniqueConstraint("war_id", "clan_side", "player_tag", name=op.f("uq_war_members_war_id")),
    )
    op.create_index("ix_war_members_player_tag", "war_members", ["player_tag"], unique=False)
    op.create_index("ix_war_members_war_id", "war_members", ["war_id"], unique=False)

    op.create_table(
        "war_attacks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("war_id", sa.Text(), nullable=False),
        sa.Column("attack_order", sa.Integer(), nullable=True),
        sa.Column("attacker_tag", sa.Text(), nullable=False),
        sa.Column("defender_tag", sa.Text(), nullable=False),
        sa.Column("stars", sa.Integer(), nullable=False),
        sa.Column("destruction", sa.Double(), nullable=False),
        sa.Column("duration_sec", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["war_id"], ["wars.war_id"], name=op.f("fk_war_attacks_war_id_wars")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_war_attacks")),
        sa.UniqueConstraint("war_id", "attack_order", "attacker_tag", "defender_tag", name=op.f("uq_war_attacks_war_id")),
    )
    op.create_index("ix_war_attacks_attacker_tag", "war_attacks", ["attacker_tag"], unique=False)
    op.create_index("ix_war_attacks_defender_tag", "war_attacks", ["defender_tag"], unique=False)
    op.create_index("ix_war_attacks_war_id", "war_attacks", ["war_id"], unique=False)

    op.create_table(
        "prediction_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("war_id", sa.Text(), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("model_version", sa.Text(), nullable=False),
        sa.Column("win_prob_home", sa.Double(), nullable=False),
        sa.Column("exp_home_stars", sa.Double(), nullable=False),
        sa.Column("exp_opp_stars", sa.Double(), nullable=False),
        sa.Column("exp_home_destruction", sa.Double(), nullable=False),
        sa.Column("exp_opp_destruction", sa.Double(), nullable=False),
        sa.Column("calibration_bucket", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["war_id"], ["wars.war_id"], name=op.f("fk_prediction_runs_war_id_wars")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prediction_runs")),
    )
    op.create_index("ix_prediction_runs_generated_at", "prediction_runs", ["generated_at"], unique=False)
    op.create_index("ix_prediction_runs_war_id", "prediction_runs", ["war_id"], unique=False)

    op.create_table(
        "player_war_rating",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("player_tag", sa.Text(), nullable=False),
        sa.Column("offense_rating", sa.Double(), nullable=False),
        sa.Column("defense_rating", sa.Double(), nullable=False),
        sa.Column("games_played", sa.Integer(), nullable=False),
        sa.Column("last_updated", sa.DateTime(timezone=True), nullable=False),
        sa.Column("composite_offense", sa.Double(), nullable=True),
        sa.Column("composite_defense", sa.Double(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_player_war_rating")),
        sa.UniqueConstraint("player_tag", name=op.f("uq_player_war_rating_player_tag")),
    )
    op.create_index("ix_player_war_rating_player_tag", "player_war_rating", ["player_tag"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_player_war_rating_player_tag", table_name="player_war_rating")
    op.drop_table("player_war_rating")

    op.drop_index("ix_prediction_runs_war_id", table_name="prediction_runs")
    op.drop_index("ix_prediction_runs_generated_at", table_name="prediction_runs")
    op.drop_table("prediction_runs")

    op.drop_index("ix_war_attacks_war_id", table_name="war_attacks")
    op.drop_index("ix_war_attacks_defender_tag", table_name="war_attacks")
    op.drop_index("ix_war_attacks_attacker_tag", table_name="war_attacks")
    op.drop_table("war_attacks")

    op.drop_index("ix_war_members_war_id", table_name="war_members")
    op.drop_index("ix_war_members_player_tag", table_name="war_members")
    op.drop_table("war_members")

    op.drop_index("ix_wars_state", table_name="wars")
    op.drop_index("ix_wars_clan_tag", table_name="wars")
    op.drop_table("wars")

    op.drop_index("ix_players_snapshot_captured_at", table_name="players_snapshot")
    op.drop_index("ix_players_snapshot_player_tag", table_name="players_snapshot")
    op.drop_table("players_snapshot")
