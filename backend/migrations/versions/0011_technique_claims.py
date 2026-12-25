"""technique claims

Revision ID: 0011
Revises: 0010
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "technique_claims",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("source_id", sa.String(), nullable=False),
        sa.Column("classification", sa.String(), nullable=False),
        sa.Column("cve_id", sa.String(collation="C"), nullable=False),
        sa.Column("technique_id", sa.String(collation="C"), nullable=False),
        sa.Column("type", sa.String(), nullable=False),
        sa.Column("comment", sa.String(), nullable=False),
        sa.Column("report_urls", ARRAY(sa.TEXT()), nullable=False),
        sa.Column("attack_version", sa.String(), nullable=False),
        sa.Column("raw_record_id", sa.BigInteger(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "classification IN ('observed', 'source_claim', 'analyst', 'inferred')",
            name=op.f("ck_technique_claims_classification"),
        ),
        sa.CheckConstraint(
            "type IN ('exploitation_technique', 'primary_impact', 'secondary_impact')",
            name=op.f("ck_technique_claims_type"),
        ),
        sa.CheckConstraint("cardinality(report_urls) > 0", name=op.f("ck_technique_claims_evidence")),
        sa.ForeignKeyConstraint(
            ["raw_record_id"], ["raw_records.id"], name=op.f("fk_technique_claims_raw_record_id")
        ),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], name=op.f("fk_technique_claims_source_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_technique_claims")),
    )
    op.create_index(op.f("ix_technique_claims_technique_id"), "technique_claims", ["technique_id"])
    op.create_index(
        "uq_technique_claims_current",
        "technique_claims",
        ["cve_id", "technique_id", "type", "source_id"],
        unique=True,
        postgresql_where=sa.text("withdrawn_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_table("technique_claims")
