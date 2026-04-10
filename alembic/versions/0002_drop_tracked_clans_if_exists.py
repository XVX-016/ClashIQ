"""Drop legacy tracked_clans table if it exists.

Revision ID: 0002_drop_tracked
Revises: 0001_initial
Create Date: 2026-04-10 17:00:00
"""
from __future__ import annotations

from alembic import op

# revision identifiers, used by Alembic.
revision = "0002_drop_tracked"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP TABLE IF EXISTS tracked_clans")


def downgrade() -> None:
    pass
