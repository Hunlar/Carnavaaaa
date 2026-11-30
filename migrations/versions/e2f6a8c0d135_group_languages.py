"""Add per-group language preferences.

Revision ID: e2f6a8c0d135
Revises: d9e2f4a6b810
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e2f6a8c0d135"
down_revision: Union[str, None] = "d9e2f4a6b810"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "group_languages",
        sa.Column("chat_id", sa.BigInteger(), primary_key=True),
        sa.Column("language_code", sa.String(length=10), nullable=False, server_default="en"),
        sa.Column("updated_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("group_languages")
