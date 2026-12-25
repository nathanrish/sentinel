"""when each source named an affected vendor or product

Revision ID: 0013
Revises: 0012
"""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

_KEYS = ("cve_id", "source_id", "entity_id")


def _columns() -> list[sa.Column[object] | sa.ForeignKeyConstraint]:
    return [
        sa.Column("cve_id", sa.String(), nullable=False),
        sa.Column("source_id", sa.String(), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(["cve_id"], ["kev_entries.cve_id"], name=op.f("fk_affected_entities_cve_id")),
        sa.ForeignKeyConstraint(["entity_id"], ["entities.id"], name=op.f("fk_affected_entities_entity_id")),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], name=op.f("fk_affected_entities_source_id")),
    ]


def upgrade() -> None:
    # The next collection fills the table again.
    op.drop_table("affected_entities")
    op.create_table(
        "affected_entities",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        *_columns(),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_affected_entities")),
    )
    op.create_index(op.f("ix_affected_entities_entity_id"), "affected_entities", ["entity_id"])
    op.create_index(
        "uq_affected_entities_current",
        "affected_entities",
        _KEYS,
        unique=True,
        postgresql_where=sa.text("withdrawn_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_table("affected_entities")
    op.create_table(
        "affected_entities", *_columns(), sa.PrimaryKeyConstraint(*_KEYS, name=op.f("pk_affected_entities"))
    )
    op.create_index(op.f("ix_affected_entities_entity_id"), "affected_entities", ["entity_id"])
