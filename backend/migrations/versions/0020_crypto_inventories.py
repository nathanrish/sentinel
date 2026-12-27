"""inventories of the cryptography in use

Revision ID: 0020
Revises: 0019
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "crypto_inventories",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("owner", sa.String(), nullable=False),
        sa.Column("authorisation", postgresql.JSONB(), nullable=False),
        sa.Column("content", postgresql.JSONB(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(r"name ~ '\S'", name=op.f("ck_crypto_inventories_name")),
        sa.CheckConstraint(r"owner ~ '\S'", name=op.f("ck_crypto_inventories_owner")),
        sa.CheckConstraint(
            "jsonb_typeof(authorisation) = 'object'", name=op.f("ck_crypto_inventories_authorisation")
        ),
        sa.ForeignKeyConstraint(
            ["account_id"], ["accounts.id"], name=op.f("fk_crypto_inventories_account_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crypto_inventories")),
    )
    op.execute(
        "CREATE TRIGGER append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON crypto_inventories "
        "FOR EACH STATEMENT EXECUTE FUNCTION reject_change()"
    )


def downgrade() -> None:
    op.drop_table("crypto_inventories")
