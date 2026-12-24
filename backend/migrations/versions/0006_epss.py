"""epss

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "epss_blocks",
        sa.Column("prefix", sa.String(collation="C"), nullable=False),
        sa.Column("scores", postgresql.ARRAY(sa.REAL()), nullable=False),
        sa.Column("percentiles", postgresql.ARRAY(sa.REAL()), nullable=False),
        sa.PrimaryKeyConstraint("prefix", name=op.f("pk_epss_blocks")),
    )
    op.create_table(
        "epss_changes",
        sa.Column("cve_id", sa.String(collation="C"), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("score", sa.REAL(), nullable=True),
        sa.PrimaryKeyConstraint("cve_id", "day", name=op.f("pk_epss_changes")),
    )
    op.create_table(
        "epss_days",
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("model_version", sa.String(), nullable=False),
        sa.Column("content_sha256", sa.LargeBinary(), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("day", name=op.f("pk_epss_days")),
    )


def downgrade() -> None:
    op.drop_table("epss_days")
    op.drop_table("epss_changes")
    op.drop_table("epss_blocks")
