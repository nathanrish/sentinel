"""vendors and products of exploited vulnerabilities

Revision ID: 0012
Revises: 0011
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "products",
        sa.Column("entity_id", sa.BigInteger(), autoincrement=False, nullable=False),
        sa.Column("vendor_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"], name=op.f("fk_products_entity_id")),
        sa.ForeignKeyConstraint(["vendor_id"], ["entities.id"], name=op.f("fk_products_vendor_id")),
        sa.PrimaryKeyConstraint("entity_id", name=op.f("pk_products")),
    )
    op.create_index(op.f("ix_products_vendor_id"), "products", ["vendor_id"])
    op.create_table(
        "entity_merges",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.Column("into_id", sa.BigInteger(), nullable=False),
        sa.Column("method", sa.String(), nullable=False),
        sa.Column("reason", sa.String(), nullable=False),
        sa.Column("source_url", sa.String(), nullable=True),
        sa.Column("merged_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("method IN ('spelling', 'review')", name=op.f("ck_entity_merges_method")),
        sa.CheckConstraint("entity_id <> into_id", name=op.f("ck_entity_merges_two_entities")),
        sa.CheckConstraint(
            "(method = 'review') = (source_url IS NOT NULL)", name=op.f("ck_entity_merges_evidence")
        ),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"], name=op.f("fk_entity_merges_entity_id")),
        sa.ForeignKeyConstraint(["into_id"], ["entities.id"], name=op.f("fk_entity_merges_into_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_entity_merges")),
    )
    op.create_index(
        "uq_entity_merges_current",
        "entity_merges",
        ["entity_id"],
        unique=True,
        postgresql_where=sa.text("ended_at IS NULL"),
    )
    op.create_table(
        "affected_entities",
        sa.Column("cve_id", sa.String(), nullable=False),
        sa.Column("source_id", sa.String(), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(["cve_id"], ["kev_entries.cve_id"], name=op.f("fk_affected_entities_cve_id")),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"], name=op.f("fk_affected_entities_entity_id")),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], name=op.f("fk_affected_entities_source_id")),
        sa.PrimaryKeyConstraint("cve_id", "source_id", "entity_id", name=op.f("pk_affected_entities")),
    )
    op.create_index(op.f("ix_affected_entities_entity_id"), "affected_entities", ["entity_id"])


def downgrade() -> None:
    op.drop_table("affected_entities")
    op.drop_table("entity_merges")
    op.drop_table("products")
    op.execute("DELETE FROM entities WHERE entity_type IN ('vendor', 'product')")
