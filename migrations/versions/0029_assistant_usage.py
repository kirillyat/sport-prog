"""assistant usage counter

Revision ID: 7d2b4e6f1a39
Revises: 5c8e1f3a7b20
Create Date: 2026-12-02 12:00:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '7d2b4e6f1a39'
down_revision: str | None = '5c8e1f3a7b20'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Новая таблица, существующие строки не трогаем — репетиция на копии
    # боевой базы не нужна.
    op.create_table(
        "assistant_usage",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("week", sa.Date(), nullable=False),
        sa.Column("tokens", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("questions", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "week"),
    )
    op.create_index("ix_assistant_usage_week", "assistant_usage", ["week"])


def downgrade() -> None:
    op.drop_table("assistant_usage")
