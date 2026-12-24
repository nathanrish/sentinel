"""cve records

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cve_records",
        sa.Column("cve_id", sa.String(collation="C"), nullable=False),
        sa.Column("rejected", sa.Boolean(), nullable=False),
        sa.Column("issuer", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("products", sa.String(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cvss_score", sa.Double(), nullable=True),
        sa.Column("cvss_severity", sa.String(), nullable=True),
        sa.Column("cvss_version", sa.String(), nullable=True),
        sa.Column("cvss_provider", sa.String(), nullable=True),
        sa.Column("scores", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("weaknesses", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("cwe_ids", postgresql.ARRAY(sa.TEXT()), nullable=False),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column("details", sa.LargeBinary(), nullable=True),
        sa.Column("content_sha256", sa.LargeBinary(), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("cve_id", name=op.f("pk_cve_records")),
    )
    op.create_index(
        "ix_cve_records_newest",
        "cve_records",
        [sa.literal_column("published_at DESC NULLS LAST"), sa.literal_column("cve_id DESC")],
        unique=False,
    )
    op.create_index(
        "ix_cve_records_cwe_ids", "cve_records", ["cwe_ids"], unique=False, postgresql_using="gin"
    )
    op.execute(
        "CREATE INDEX ix_cve_records_search ON cve_records USING gin (to_tsvector('simple'::regconfig, "
        "name || ' ' || products || ' ' || coalesce(description, '')))"
    )


def downgrade() -> None:
    op.drop_index("ix_cve_records_search", table_name="cve_records")
    op.drop_index("ix_cve_records_cwe_ids", table_name="cve_records", postgresql_using="gin")
    op.drop_index("ix_cve_records_newest", table_name="cve_records")
    op.drop_table("cve_records")
