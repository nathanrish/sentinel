"""nvd

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The date alone keeps the list fast, and the index at half the size.
    op.drop_index("ix_cve_records_newest", table_name="cve_records")
    op.create_index(
        "ix_cve_records_published_at", "cve_records", [sa.literal_column("published_at DESC NULLS LAST")]
    )
    # NVD fills in scores of many old CVEs. By default, PostgreSQL frees the space of the replaced rows only
    # when a fifth of the table is dead, which could exceed a small database's limit.
    op.execute("ALTER TABLE cve_records SET (autovacuum_vacuum_scale_factor = 0.02)")
    op.create_table(
        "nvd_blocks",
        sa.Column("prefix", sa.String(collation="C"), nullable=False),
        sa.Column("entries", sa.LargeBinary(), nullable=False),
        sa.PrimaryKeyConstraint("prefix", name=op.f("pk_nvd_blocks")),
    )
    op.create_table(
        "nvd_sync",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("next_index", sa.Integer(), nullable=True),
        sa.Column("synced_until", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("id = 1", name=op.f("ck_nvd_sync_single")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_nvd_sync")),
    )


def downgrade() -> None:
    op.drop_index("ix_cve_records_published_at", table_name="cve_records")
    op.create_index(
        "ix_cve_records_newest",
        "cve_records",
        [sa.literal_column("published_at DESC NULLS LAST"), sa.literal_column("cve_id DESC")],
    )
    op.drop_table("nvd_sync")
    op.drop_table("nvd_blocks")
    op.execute("ALTER TABLE cve_records RESET (autovacuum_vacuum_scale_factor)")
