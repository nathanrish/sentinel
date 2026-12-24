"""kev entries

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "kev_entries",
        sa.Column("cve_id", sa.String(), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.Column("raw_record_id", sa.BigInteger(), nullable=False),
        sa.Column("vendor", sa.String(), nullable=False),
        sa.Column("product", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("required_action", sa.String(), nullable=False),
        sa.Column("date_added", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("known_ransomware_use", sa.Boolean(), nullable=True),
        sa.Column("cwes", postgresql.ARRAY(sa.TEXT()), nullable=False),
        sa.Column("notes", sa.String(), nullable=False),
        sa.Column("first_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"], name=op.f("fk_kev_entries_entity_id")),
        sa.ForeignKeyConstraint(
            ["raw_record_id"], ["raw_records.id"], name=op.f("fk_kev_entries_raw_record_id")
        ),
        sa.PrimaryKeyConstraint("cve_id", name=op.f("pk_kev_entries")),
        sa.UniqueConstraint("entity_id", name=op.f("uq_kev_entries_entity_id")),
    )
    op.create_index("ix_kev_entries_newest", "kev_entries", ["date_added", "cve_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_kev_entries_newest", table_name="kev_entries")
    op.drop_table("kev_entries")
