"""add public API keys

Revision ID: 4b6c7d8e9f01
Revises: 3a5258861d92
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.database import JSONBVariant, UTCDateTime

revision: str = "4b6c7d8e9f01"
down_revision: str | Sequence[str] | None = "3a5258861d92"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "api_keys",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("prefix", sa.String(length=16), nullable=False),
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("scopes", JSONBVariant, nullable=False),
        sa.Column("created_at", UTCDateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("last_used_at", UTCDateTime(), nullable=True),
        sa.Column("revoked_at", UTCDateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("api_keys_user_id_fkey"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("api_keys_pkey")),
        sa.UniqueConstraint("key_hash", name=op.f("api_keys_key_hash_key")),
    )
    op.create_index(op.f("api_keys_user_id_idx"), "api_keys", ["user_id"], unique=False)
    op.create_index(op.f("api_keys_key_hash_idx"), "api_keys", ["key_hash"], unique=True)

    op.add_column(
        "generations", sa.Column("origin", sa.String(20), server_default="web", nullable=False)
    )
    op.add_column("generations", sa.Column("result_kind", sa.String(20), nullable=True))
    with op.batch_alter_table("conversations") as batch:
        batch.add_column(sa.Column("public_idempotency_key", sa.String(200), nullable=True))
        batch.create_unique_constraint(
            "conversations_owner_public_idempotency_key",
            ["owner_id", "public_idempotency_key"],
        )


def downgrade() -> None:
    with op.batch_alter_table("conversations") as batch:
        batch.drop_constraint("conversations_owner_public_idempotency_key", type_="unique")
        batch.drop_column("public_idempotency_key")
    op.drop_column("generations", "result_kind")
    op.drop_column("generations", "origin")
    op.drop_index(op.f("api_keys_key_hash_idx"), table_name="api_keys")
    op.drop_index(op.f("api_keys_user_id_idx"), table_name="api_keys")
    op.drop_table("api_keys")
