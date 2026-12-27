"""certificates of malware servers

Revision ID: 0017
Revises: 0016
"""

import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "certificates",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("source_id", sa.String(), nullable=False),
        sa.Column("classification", sa.String(), nullable=False),
        sa.Column("sha1", sa.String(), nullable=False),
        sa.Column("listed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(), nullable=False),
        sa.Column("family", sa.String(), nullable=True),
        sa.Column("family_key", sa.String(), nullable=True),
        sa.Column("first_run_id", sa.Uuid(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "classification IN ('observed', 'source_claim', 'analyst', 'inferred')",
            name=op.f("ck_certificates_classification"),
        ),
        sa.CheckConstraint("sha1 ~ '^[0-9a-f]{40}$'", name=op.f("ck_certificates_sha1")),
        sa.CheckConstraint("(family IS NULL) = (family_key IS NULL)", name=op.f("ck_certificates_family")),
        sa.ForeignKeyConstraint(
            ["first_run_id"], ["source_runs.id"], name=op.f("fk_certificates_first_run_id")
        ),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], name=op.f("fk_certificates_source_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_certificates")),
    )
    op.create_index(
        "uq_certificates_current",
        "certificates",
        ["source_id", "sha1"],
        unique=True,
        postgresql_where=sa.text("withdrawn_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_table("certificates")
