"""what sources say about the names of threat actors

Revision ID: 0014
Revises: 0013
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "actor_records",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("source_id", sa.String(), nullable=False),
        sa.Column("classification", sa.String(), nullable=False),
        sa.Column("key", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("aliases", ARRAY(sa.TEXT()), nullable=False),
        sa.Column("name_keys", ARRAY(sa.TEXT()), nullable=False),
        sa.Column("report_urls", ARRAY(sa.TEXT()), nullable=False),
        sa.Column("raw_record_id", sa.BigInteger(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "classification IN ('observed', 'source_claim', 'analyst', 'inferred')",
            name=op.f("ck_actor_records_classification"),
        ),
        sa.CheckConstraint("cardinality(report_urls) > 0", name=op.f("ck_actor_records_evidence")),
        sa.ForeignKeyConstraint(
            ["raw_record_id"], ["raw_records.id"], name=op.f("fk_actor_records_raw_record_id")
        ),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], name=op.f("fk_actor_records_source_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_actor_records")),
    )
    op.create_index(
        "uq_actor_records_current",
        "actor_records",
        ["source_id", "key"],
        unique=True,
        postgresql_where=sa.text("withdrawn_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_table("actor_records")
